<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as L from 'leaflet'
import { ensureSeed, tasks } from '../../store/chief'

onMounted(() => ensureSeed())

const route = useRoute()
const router = useRouter()

const mapEl = ref<HTMLDivElement | null>(null)
const map = ref<any>(null)
let marker: any = null

const taskId = Number(route.params.id) || 0

const back = async () => {
  await router.back()
}

const navigate = () => {
  const t = tasks.value.find((x) => x.id === taskId)
  if (!t || !t.lon || !t.lat) return

  const name = encodeURIComponent(t.category || '目标位置')
  const lon = t.lon
  const lat = t.lat

  const provider = localStorage.getItem('tumugi_nav_provider') || 'amap'

  const openWithFallback = (nativeUrl: string, webUrl: string) => {
    try {
      window.location.assign(nativeUrl)
      window.setTimeout(() => {
        window.location.assign(webUrl)
      }, 800)
    } catch {
      window.location.assign(webUrl)
    }
  }

  if (provider === 'baidu') {
    const webUrl = `https://api.map.baidu.com/direction?destination=latlng:${lat},${lon}|name:${name}&mode=driving&output=html&src=tumugi`
    const nativeUrl = `baidumap://map/direction?destination=latlng:${lat},${lon}|name:${name}&mode=driving&src=tumugi`
    openWithFallback(nativeUrl, webUrl)
    return
  }

  if (provider === 'tencent') {
    const webUrl = `https://apis.map.qq.com/uri/v1/routeplan?type=drive&to=${name}&tocoord=${lat},${lon}`
    const nativeUrl = `qqmap://map/routeplan?type=drive&to=${name}&tocoord=${lat},${lon}`
    openWithFallback(nativeUrl, webUrl)
    return
  }

  const webUrl = `https://uri.amap.com/navigation?to=${lon},${lat},${name}&mode=car&policy=1&callnative=1`
  const nativeUrl = `amapuri://route/plan/?dlat=${lat}&dlon=${lon}&dname=${name}&dev=0&t=0`
  openWithFallback(nativeUrl, webUrl)
}

const buildPinIcon = () => {
  const svg = `
  <svg xmlns="http://www.w3.org/2000/svg" width="36" height="46" viewBox="0 0 36 46">
    <path d="M18 45c-5.7-7.8-15-16.9-15-26.4C3 8.5 9.7 2 18 2s15 6.5 15 16.6C33 28.1 23.7 37.2 18 45z" fill="#ef4444" stroke="#ffffff" stroke-width="3"/>
    <circle cx="18" cy="18" r="6" fill="#ffffff"/>
  </svg>`
  return L.divIcon({
    className: 'task-pin',
    html: svg,
    iconSize: [36, 46],
    iconAnchor: [18, 45],
  })
}

const init = async () => {
  await nextTick()
  const el = mapEl.value
  if (!el) return

  const t = tasks.value.find((x) => x.id === taskId)
  if (!t || !t.lon || !t.lat) return

  if (map.value) {
    map.value.remove()
    map.value = null
  }

  const m = L.map(el, {
    zoomControl: false,
    attributionControl: false,
  })

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
  }).addTo(m)

  const ll = L.latLng(t.lat, t.lon)
  m.setView(ll, 15)

  marker = L.marker(ll, { icon: buildPinIcon() }).addTo(m)
  marker.bindPopup(`<b>违规类型：</b>${t.category || '-'}`)

  map.value = m
}

onMounted(init)

onUnmounted(() => {
  try {
    if (map.value) map.value.remove()
  } catch {
    // ignore
  }
  map.value = null
  marker = null
})
</script>

<template>
  <div class="page">
    <div class="top">
      <button class="back" @click="back">←</button>
      <div class="title">位置</div>
      <div class="spacer" />
      <button class="nav" @click="navigate">导航</button>
    </div>

    <div ref="mapEl" class="map" />

    <div class="tip">点击红点查看违规类型</div>
  </div>
</template>

<style scoped>
.page {
  position: fixed;
  inset: 0;
  background: #fff;
  z-index: 50;
  isolation: isolate;
}

.top {
  position: fixed;
  left: 12px;
  right: 12px;
  top: 12px;
  height: 48px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 12px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(0, 0, 0, 0.06);
  backdrop-filter: blur(8px);
  z-index: 5000;
  pointer-events: auto;
}

.back {
  border: 0;
  background: #f3f4f6;
  border-radius: 12px;
  width: 40px;
  height: 40px;
  font-weight: 900;
}

.title {
  font-weight: 900;
  color: #111827;
}

.spacer {
  flex: 1;
}

.nav {
  border: 0;
  background: #16a34a;
  color: #fff;
  border-radius: 12px;
  height: 40px;
  padding: 0 14px;
  font-weight: 900;
}

.map {
  position: absolute;
  inset: 0;
  z-index: 1;
}

.tip {
  position: fixed;
  left: 12px;
  right: 12px;
  bottom: 20px;
  padding: 12px;
  border-radius: 16px;
  background: rgba(17, 24, 39, 0.78);
  color: #fff;
  font-size: 13px;
  font-weight: 800;
  text-align: center;
  z-index: 5000;
  pointer-events: none;
}
</style>
