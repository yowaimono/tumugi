<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import * as L from 'leaflet'
import { http } from '../../api/http'

type RegionOut = {
  id: number
  name: string
  email: string | null
  phone: string | null
  polygon_json: string | null
  min_lon: number | null
  min_lat: number | null
  max_lon: number | null
  max_lat: number | null
}

const router = useRouter()

const loading = ref(false)
const error = ref('')
const region = ref<RegionOut | null>(null)

const mapEl = ref<HTMLDivElement | null>(null)
const map = ref<any>(null)
let overlay: any = null

function parsePolygon(value: string): [number, number][] | null {
  let obj: any
  try {
    obj = JSON.parse(value)
  } catch {
    return null
  }

  let points: any = null
  if (Array.isArray(obj)) {
    points = obj
  } else if (obj && typeof obj === 'object') {
    if (Array.isArray(obj.points)) points = obj.points
    else if (Array.isArray(obj.coordinates)) points = obj.coordinates
  }
  if (!Array.isArray(points) || points.length < 3) return null

  const out: [number, number][] = []
  for (const p of points) {
    if (Array.isArray(p) && p.length >= 2) {
      const lon = Number(p[0])
      const lat = Number(p[1])
      if (Number.isFinite(lon) && Number.isFinite(lat)) out.push([lon, lat])
    }
  }
  if (out.length < 3) return null
  const first = out[0]
  const last = out[out.length - 1]
  if (first && last && first[0] === last[0] && first[1] === last[1]) out.pop()
  return out
}

async function ensureMap() {
  await nextTick()
  if (!mapEl.value) return

  if (!map.value) {
    const m = L.map(mapEl.value, {
      zoomControl: true,
      doubleClickZoom: true,
    })

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(m)

    m.setView([30.0, 114.0], 5)
    map.value = m
  }

  map.value.invalidateSize()
}

function setOverlay(r: RegionOut) {
  const m: any = map.value
  if (!m) return

  if (overlay) {
    overlay.remove()
    overlay = null
  }

  const polyPoints = r.polygon_json ? parsePolygon(r.polygon_json) : null

  if (polyPoints && polyPoints.length >= 3) {
    const latlngs = polyPoints.map((p) => L.latLng(p[1], p[0]))
    const polygon = L.polygon(latlngs, {
      color: '#0ea5a4',
      weight: 3,
      fillColor: '#2dd4bf',
      fillOpacity: 0.22,
    })
    polygon.addTo(m as any)
    overlay = polygon
    m.fitBounds(polygon.getBounds(), { padding: [18, 18] })
    return
  }

  if (r.min_lon != null && r.min_lat != null && r.max_lon != null && r.max_lat != null) {
    const bounds = L.latLngBounds(
      L.latLng(r.min_lat, r.min_lon),
      L.latLng(r.max_lat, r.max_lon),
    )
    const rect = L.rectangle(bounds, {
      color: '#0ea5a4',
      weight: 3,
      fillColor: '#2dd4bf',
      fillOpacity: 0.12,
      dashArray: '6 6',
    })
    rect.addTo(m as any)
    overlay = rect
    m.fitBounds(bounds, { padding: [18, 18] })
    return
  }

  error.value = '该责任区域未配置 polygon 或 bbox，无法在地图上展示'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const resp = await http.get('/chief/region')
    const data = resp.data as RegionOut
    region.value = data
    await ensureMap()
    setOverlay(data)
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '加载失败'
    region.value = null
  } finally {
    loading.value = false
  }
}

const goBack = async () => {
  if (router.options.history.state.back) {
    await router.back()
  } else {
    await router.push('/')
  }
}

onMounted(load)

onUnmounted(() => {
  if (map.value) {
    map.value.remove()
    map.value = null
  }
  overlay = null
})
</script>

<template>
  <div class="screen">
    <header class="topbar">
      <button class="back" @click="goBack">返回</button>
      <div class="title">
        {{ region?.name || '责任区域' }}
      </div>
      <div style="width: 56px"></div>
    </header>

    <div class="map" ref="mapEl"></div>

    <div v-if="loading" class="toast">加载中…</div>
    <div v-else-if="error" class="toast warn">{{ error }}</div>
  </div>
</template>

<style scoped>
.screen {
  position: fixed;
  inset: 0;
  background: #fff;
}

.topbar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 52px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 12px;
  background: rgba(255, 255, 255, 0.96);
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
  backdrop-filter: blur(8px);
  z-index: 10;
}

.back {
  height: 34px;
  padding: 0 10px;
  border-radius: 10px;
  border: 1px solid rgba(75, 175, 160, 0.35);
  background: rgba(149, 213, 200, 0.18);
  color: #0f766e;
  font-weight: 800;
}

.title {
  font-weight: 900;
  color: #111827;
  font-size: 14px;
  max-width: 65%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.map {
  position: absolute;
  inset: 52px 0 0 0;
}

.toast {
  position: absolute;
  left: 50%;
  transform: translateX(-50%);
  bottom: 18px;
  background: rgba(17, 24, 39, 0.86);
  color: #fff;
  font-size: 12px;
  padding: 10px 12px;
  border-radius: 12px;
  max-width: calc(100% - 24px);
  z-index: 20;
}

.toast.warn {
  background: rgba(245, 158, 11, 0.92);
}
</style>
