from __future__ import annotations

import argparse
import asyncio
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import httpx
from sqlalchemy import select, text
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.auth import hash_password
from app.config import get_settings
from app.db import AsyncSessionLocal, Base, engine
from app.models import AdministrativeDivision, User


@dataclass(frozen=True)
class SourceSpec:
    name: str
    url: str
    local_name: str
    fmt: str = "json"


_SOURCES: list[SourceSpec] = [
    SourceSpec(
        name="provinces",
        url="https://raw.githubusercontent.com/modood/Administrative-divisions-of-China/master/dist/provinces.json",
        local_name="provinces.json",
        fmt="json",
    ),
    SourceSpec(
        name="cities",
        url="https://raw.githubusercontent.com/modood/Administrative-divisions-of-China/master/dist/cities.json",
        local_name="cities.json",
        fmt="json",
    ),
    SourceSpec(
        name="areas",
        url="https://raw.githubusercontent.com/modood/Administrative-divisions-of-China/master/dist/areas.json",
        local_name="areas.json",
        fmt="json",
    ),
    SourceSpec(
        name="streets",
        url="https://raw.githubusercontent.com/modood/Administrative-divisions-of-China/master/dist/streets.csv",
        local_name="streets.csv",
        fmt="csv",
    ),
    SourceSpec(
        name="villages",
        url="https://raw.githubusercontent.com/modood/Administrative-divisions-of-China/master/dist/villages.csv",
        local_name="villages.csv",
        fmt="csv",
    ),
]


def _code_level(code: str) -> int | None:
    c = (code or "").strip()
    if not c.isdigit():
        return None
    n = len(c)
    if n == 2:
        return 1
    if n == 4:
        return 2
    if n == 6:
        return 3
    if n == 9:
        return 4
    if n == 12:
        return 5
    return None


def _infer_parent_code(item: dict[str, Any]) -> str | None:
    for k in ("streetCode", "areaCode", "cityCode", "provinceCode", "parentCode"):
        v = item.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return None


def _load_json_array(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"Invalid JSON array: {path}")
    out: list[dict[str, Any]] = []
    for x in data:
        if isinstance(x, dict):
            out.append(x)
    return out


def _iter_csv_dicts(path: Path) -> Iterable[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not isinstance(row, dict):
                continue
            out: dict[str, Any] = {}
            for k, v in row.items():
                if not k:
                    continue
                if v is None:
                    continue
                out[str(k)] = str(v)
            yield out


async def _download_if_missing(*, client: httpx.AsyncClient, url: str, path: Path, force: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force:
        return

    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        async with client.stream("GET", url) as r:
            r.raise_for_status()
            with tmp.open("wb") as f:
                async for chunk in r.aiter_bytes():
                    if chunk:
                        f.write(chunk)
        tmp.replace(path)
    finally:
        if tmp.exists() and not path.exists():
            try:
                tmp.unlink()
            except Exception:
                pass


def _iter_division_rows(*, specs: list[SourceSpec], data_dir: Path) -> Iterable[dict[str, Any]]:
    for spec in specs:
        path = data_dir / spec.local_name
        if spec.fmt == "csv":
            iterable: Iterable[dict[str, Any]] = _iter_csv_dicts(path)
        else:
            iterable = _load_json_array(path)

        for item in iterable:
            code = item.get("code")
            name = item.get("name")
            if not isinstance(code, str) or not code.strip() or not isinstance(name, str) or not name.strip():
                continue
            code = code.strip()
            name = name.strip()
            level = _code_level(code)
            if level is None:
                continue
            parent = _infer_parent_code(item)
            yield {
                "code": code,
                "name": name,
                "level": level,
                "parent_code": parent,
            }


def _chunked(it: Iterable[dict[str, Any]], n: int) -> Iterable[list[dict[str, Any]]]:
    buf: list[dict[str, Any]] = []
    for x in it:
        buf.append(x)
        if len(buf) >= n:
            yield buf
            buf = []
    if buf:
        yield buf


async def upsert_divisions(*, data_dir: Path, force_download: bool) -> int:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for stmt in [
            "DROP TABLE IF EXISTS administrators",
        ]:
            try:
                await conn.execute(text(stmt))
            except Exception:
                pass
        for stmt in [
            "ALTER TABLE users ADD COLUMN division_code VARCHAR(12)",
            "ALTER TABLE users ADD COLUMN chief_level INTEGER",
        ]:
            try:
                await conn.execute(text(stmt))
            except Exception:
                pass

    async with httpx.AsyncClient(timeout=httpx.Timeout(600.0, connect=60.0)) as client:
        for spec in _SOURCES:
            await _download_if_missing(
                client=client,
                url=spec.url,
                path=data_dir / spec.local_name,
                force=force_download,
            )

    total = 0
    async with AsyncSessionLocal() as session:
        async with session.begin():
            for chunk in _chunked(_iter_division_rows(specs=_SOURCES, data_dir=data_dir), 5000):
                stmt = sqlite_insert(AdministrativeDivision).values(chunk)
                stmt = stmt.on_conflict_do_update(
                    index_elements=[AdministrativeDivision.code],
                    set_={
                        "name": stmt.excluded.name,
                        "level": stmt.excluded.level,
                        "parent_code": stmt.excluded.parent_code,
                    },
                )
                await session.execute(stmt)
                total += len(chunk)
    return total


async def ensure_admin_account(*, username: str, password: str) -> None:
    async with AsyncSessionLocal() as session:
        existing = (await session.execute(select(User).where(User.username == username))).scalar_one_or_none()
        if existing is not None:
            return
        u = User(username=username, password_hash=hash_password(password), role="admin")
        session.add(u)
        await session.commit()


async def create_chief_accounts(
    *,
    password: str,
    include_levels: set[int],
    create_root: bool,
) -> int:
    created = 0
    pwd_hash = hash_password(password)

    async with AsyncSessionLocal() as session:
        if create_root:
            root_username = "chief_root"
            existing = (await session.execute(select(User).where(User.username == root_username))).scalar_one_or_none()
            if existing is None:
                session.add(
                    User(
                        username=root_username,
                        password_hash=pwd_hash,
                        role="chief",
                        division_code=None,
                        chief_level=0,
                    )
                )
                await session.commit()
                created += 1

    async with AsyncSessionLocal() as session:
        async with session.begin():
            buf: list[dict[str, Any]] = []
            stream = await session.stream(select(AdministrativeDivision.code, AdministrativeDivision.level))
            async for code, level in stream:
                if not isinstance(level, int) or level not in include_levels:
                    continue
                if not isinstance(code, str) or not code:
                    continue
                username = f"chief_{code}"
                buf.append(
                    {
                        "username": username,
                        "password_hash": pwd_hash,
                        "role": "chief",
                        "division_code": code,
                        "chief_level": int(level),
                    }
                )
                if len(buf) >= 5000:
                    stmt = sqlite_insert(User).values(buf)
                    stmt = stmt.on_conflict_do_nothing(index_elements=[User.username])
                    res = await session.execute(stmt)
                    try:
                        created += int(res.rowcount or 0)
                    except Exception:
                        pass
                    buf = []

            if buf:
                stmt = sqlite_insert(User).values(buf)
                stmt = stmt.on_conflict_do_nothing(index_elements=[User.username])
                res = await session.execute(stmt)
                try:
                    created += int(res.rowcount or 0)
                except Exception:
                    pass

    return created


async def main_async(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Init China administrative divisions and chief accounts")
    parser.add_argument(
        "--data-dir",
        default=str(Path(__file__).resolve().parents[1] / "data" / "china_divisions"),
        help="Where to cache downloaded division datasets",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Force re-download datasets even if cached",
    )
    parser.add_argument(
        "--create-admin",
        action="store_true",
        help="Create an initial admin account if missing",
    )
    parser.add_argument("--admin-username", default="admin", help="Initial admin username")
    parser.add_argument(
        "--admin-password",
        default="Tumugi@123456",
        help="Initial admin password",
    )
    parser.add_argument(
        "--password",
        default="Tumugi@123456",
        help="Unified initial password for chief accounts",
    )
    parser.add_argument(
        "--chief-levels",
        default="1,2,3,4,5",
        help="Comma-separated chief levels to create: 1(province),2(city),3(county),4(street),5(village)",
    )
    parser.add_argument(
        "--no-chief-root",
        action="store_true",
        help="Do not create highest-level chief_root account",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    _ = settings

    data_dir = Path(args.data_dir)
    inserted = await upsert_divisions(data_dir=data_dir, force_download=bool(args.force_download))

    if args.create_admin:
        await ensure_admin_account(username=str(args.admin_username), password=str(args.admin_password))

    include_levels: set[int] = set()
    for p in str(args.chief_levels).split(","):
        p = p.strip()
        if not p:
            continue
        try:
            include_levels.add(int(p))
        except Exception:
            pass

    chiefs_created = await create_chief_accounts(
        password=str(args.password),
        include_levels=include_levels,
        create_root=not bool(args.no_chief_root),
    )

    print(
        json.dumps(
            {
                "ok": True,
                "db": str(get_settings().resolved_db_path),
                "divisions_upserted": inserted,
                "chiefs_created": chiefs_created,
                "levels": sorted(list(include_levels)),
            },
            ensure_ascii=False,
        )
    )
    return 0


def main() -> int:
    return asyncio.run(main_async())


if __name__ == "__main__":
    raise SystemExit(main())
