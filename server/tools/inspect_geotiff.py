from __future__ import annotations

import argparse


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="GeoTIFF file path")
    args = parser.parse_args()

    try:
        import rasterio  # type: ignore
        from rasterio.warp import transform_bounds  # type: ignore
    except Exception as e:
        raise SystemExit(
            "Missing dependency: rasterio. Install with: pip install rasterio pyproj\n"
            f"Original error: {e}"
        )

    with rasterio.open(args.path) as ds:
        print(f"path: {args.path}")
        print(f"driver: {ds.driver}")
        print(f"size: {ds.width} x {ds.height}")
        print(f"bands: {ds.count}")
        print(f"dtype: {ds.dtypes}")
        print(f"crs: {ds.crs}")
        print(f"transform: {ds.transform}")
        print(f"bounds(native): {ds.bounds}")

        if ds.crs is None:
            print("\nNo CRS found; cannot compute lon/lat bounds")
            return 0

        try:
            wgs84_bounds = transform_bounds(ds.crs, "EPSG:4326", *ds.bounds, densify_pts=21)
        except Exception as e:
            print(f"\nFailed to transform bounds to EPSG:4326: {e}")
            return 0

        min_lon, min_lat, max_lon, max_lat = wgs84_bounds
        print("\n--- EPSG:4326 bounds ---")
        print(f"min_lon: {min_lon}")
        print(f"min_lat: {min_lat}")
        print(f"max_lon: {max_lon}")
        print(f"max_lat: {max_lat}")

        corners = {
            "top_left": (min_lon, max_lat),
            "top_right": (max_lon, max_lat),
            "bottom_left": (min_lon, min_lat),
            "bottom_right": (max_lon, min_lat),
        }
        print("\n--- corners (lon, lat) ---")
        for k, (lon, lat) in corners.items():
            print(f"{k}: {lon}, {lat}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
