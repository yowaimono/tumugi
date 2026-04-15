<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { http } from '../../api/http'
import * as L from 'leaflet'
import 'leaflet-draw'

type Region = {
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

const loading = ref(false)
const list = ref<Region[]>([])
const dialogOpen = ref(false)
const editingId = ref<number | null>(null)
const error = ref('')

const form = ref({
  name: '',
  email: '',
  phone: '',
  polygon_json: '',
  min_lon: undefined as number | undefined,
  min_lat: undefined as number | undefined,
  max_lon: undefined as number | undefined,
  max_lat: undefined as number | undefined,
})

const dialogTitle = computed(() => (editingId.value == null ? '新增责任区域' : '编辑责任区域'))

const mapEl = ref<HTMLDivElement | null>(null)
const map = ref<L.Map | null>(null)
const drawnItems = ref<L.FeatureGroup | null>(null)
const polygonDraw = ref<any>(null)
const polygonEdit = ref<any>(null)

const mapMode = ref<'idle' | 'drawing' | 'editing'>('idle')
const hasPolygon = ref(false)

// Fix default marker icon URLs under Vite build
// (leaflet default config expects assets in a different path)
const iconRetinaUrl = new URL('leaflet/dist/images/marker-icon-2x.png', import.meta.url).toString()
const iconUrl = new URL('leaflet/dist/images/marker-icon.png', import.meta.url).toString()
const shadowUrl = new URL('leaflet/dist/images/marker-shadow.png', import.meta.url).toString()
L.Icon.Default.mergeOptions({ iconRetinaUrl, iconUrl, shadowUrl })

const regionsCount = computed(() => list.value.length)

async function refresh() {
  loading.value = true
  try {
    const resp = await http.get('/admin/admins')
    list.value = resp.data
  } finally {
    loading.value = false
  }
}

function _setPolygonFromLatLngs(latlngs: L.LatLng[]) {
  if (!latlngs || latlngs.length < 3) {
    form.value.polygon_json = ''
    form.value.min_lon = undefined
    form.value.min_lat = undefined
    form.value.max_lon = undefined
    form.value.max_lat = undefined
    return
  }

  const points: [number, number][] = latlngs.map(
    (p) => [Number(p.lng.toFixed(6)), Number(p.lat.toFixed(6))] as [number, number],
  )
  form.value.polygon_json = JSON.stringify(points)

  const lons = points.map((p) => p[0])
  const lats = points.map((p) => p[1])
  form.value.min_lon = Math.min(...lons)
  form.value.max_lon = Math.max(...lons)
  form.value.min_lat = Math.min(...lats)
  form.value.max_lat = Math.max(...lats)
}

function _getFirstPolygonLatLngs(): L.LatLng[] | null {
  const fg = drawnItems.value
  if (!fg) return null

  let found: any = null
  fg.eachLayer((layer: L.Layer) => {
    if (found) return
    const anyLayer: any = layer as any
    if (anyLayer && typeof anyLayer.getLatLngs === 'function') {
      found = anyLayer
    }
  })
  if (!found) return null

  const all = found.getLatLngs() as unknown as L.LatLng[][] | L.LatLng[][][]
  const ring = Array.isArray(all) && all.length > 0 ? (all as any)[0] : null
  if (!Array.isArray(ring)) return null
  return ring as L.LatLng[]
}

function _syncFormFromDrawn() {
  const ring = _getFirstPolygonLatLngs()
  if (!ring) {
    hasPolygon.value = false
    _setPolygonFromLatLngs([] as any)
    return
  }
  hasPolygon.value = true
  _setPolygonFromLatLngs(ring)
}

function _clearDrawn() {
  polygonDraw.value?.disable?.()
  polygonEdit.value?.disable?.()
  mapMode.value = 'idle'
  hasPolygon.value = false
  drawnItems.value?.clearLayers()
  _setPolygonFromLatLngs([] as any)
}

function _loadPolygonFromForm() {
  if (!form.value.polygon_json) return
  let obj: any
  try {
    obj = JSON.parse(form.value.polygon_json)
  } catch {
    return
  }
  if (!Array.isArray(obj) || obj.length < 3) return

  const latlngs: L.LatLng[] = []
  for (const p of obj) {
    if (Array.isArray(p) && p.length >= 2) {
      const lon = Number(p[0])
      const lat = Number(p[1])
      if (Number.isFinite(lon) && Number.isFinite(lat)) {
        latlngs.push(L.latLng(lat, lon))
      }
    }
  }
  if (latlngs.length < 3) return

  const fg = drawnItems.value
  if (!fg) return
  fg.clearLayers()
  const poly = L.polygon(latlngs, { color: '#0ea5a4', weight: 3, fillOpacity: 0.2 })
  fg.addLayer(poly)
  map.value?.fitBounds(poly.getBounds(), { padding: [18, 18] })
  hasPolygon.value = true
  _syncFormFromDrawn()
}

async function _ensureMapReady() {
  await nextTick()
  if (!mapEl.value) return

  if (!map.value) {
    const m = L.map(mapEl.value, {
      zoomControl: true,
      doubleClickZoom: false,
    })

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(m)

    const fg = new L.FeatureGroup()
    fg.addTo(m)

    polygonDraw.value = new (L as any).Draw.Polygon(m, {
      allowIntersection: false,
      showArea: true,
      shapeOptions: { color: '#0ea5a4', weight: 3, fillOpacity: 0.2 },
    })

    polygonEdit.value = new (L as any).EditToolbar.Edit(m, {
      featureGroup: fg,
    })

    m.on((L as any).Draw.Event.CREATED, (e: any) => {
      fg.clearLayers()
      fg.addLayer(e.layer)
      _syncFormFromDrawn()
      mapMode.value = 'idle'
    })
    m.on((L as any).Draw.Event.EDITED, () => {
      _syncFormFromDrawn()
    })
    m.on((L as any).Draw.Event.DELETED, () => {
      _syncFormFromDrawn()
    })

    // Default view: China mainland approx.
    m.setView([30.0, 114.0], 5)

    map.value = m
    drawnItems.value = fg
  }

  map.value?.invalidateSize()
  _loadPolygonFromForm()
}

function startDrawPolygon() {
  polygonEdit.value?.disable?.()
  const fg = drawnItems.value
  if (fg) fg.clearLayers()
  _setPolygonFromLatLngs([] as any)
  hasPolygon.value = false
  polygonDraw.value?.enable?.()
  mapMode.value = 'drawing'
}

function finishDrawPolygon() {
  if (mapMode.value !== 'drawing') return
  // Finish current polygon: leaflet-draw uses click-to-add points, and finish via double-click or completeShape()
  polygonDraw.value?.completeShape?.()
  polygonDraw.value?.disable?.()
  mapMode.value = 'idle'
}

function enterEditPolygon() {
  const ring = _getFirstPolygonLatLngs()
  if (!ring) return
  polygonDraw.value?.disable?.()
  polygonEdit.value?.enable?.()
  mapMode.value = 'editing'
}

function finishEditPolygon() {
  if (mapMode.value !== 'editing') return
  try {
    polygonEdit.value?.save?.()
  } catch {
    // ignore
  }
  polygonEdit.value?.disable?.()
  _syncFormFromDrawn()
  mapMode.value = 'idle'
}

function openCreate() {
  error.value = ''
  editingId.value = null
  form.value = {
    name: '',
    email: '',
    phone: '',
    polygon_json: '',
    min_lon: undefined,
    min_lat: undefined,
    max_lon: undefined,
    max_lat: undefined,
  }
  dialogOpen.value = true
}

function openEdit(row: Region) {
  error.value = ''
  editingId.value = row.id
  form.value = {
    name: row.name,
    email: row.email || '',
    phone: row.phone || '',
    polygon_json: row.polygon_json || '',
    min_lon: row.min_lon ?? undefined,
    min_lat: row.min_lat ?? undefined,
    max_lon: row.max_lon ?? undefined,
    max_lat: row.max_lat ?? undefined,
  }
  dialogOpen.value = true
}

async function saveRegion() {
  error.value = ''
  if (!form.value.name.trim()) {
    error.value = '请输入区域名称'
    return
  }
  loading.value = true
  try {
    const payload = {
      name: form.value.name,
      email: form.value.email || null,
      phone: form.value.phone || null,
      polygon_json: form.value.polygon_json || null,
      min_lon: form.value.min_lon ?? null,
      min_lat: form.value.min_lat ?? null,
      max_lon: form.value.max_lon ?? null,
      max_lat: form.value.max_lat ?? null,
    }

    if (editingId.value == null) {
      await http.post('/admin/admins', payload)
    } else {
      await http.put(`/admin/admins/${editingId.value}`, payload)
    }

    dialogOpen.value = false
    _clearDrawn()
    await refresh()
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '保存失败'
  } finally {
    loading.value = false
  }
}

async function removeRegion(row: Region) {
  error.value = ''
  loading.value = true
  try {
    await http.delete(`/admin/admins/${row.id}`)
    await refresh()
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '删除失败'
  } finally {
    loading.value = false
  }
}

onMounted(refresh)

watch(
  () => dialogOpen.value,
  async (open) => {
    if (open) {
      await _ensureMapReady()
    } else {
      polygonDraw.value?.disable?.()
      polygonEdit.value?.disable?.()
      mapMode.value = 'idle'
      editingId.value = null
      error.value = ''
    }
  },
)

onUnmounted(() => {
  if (map.value) {
    map.value.remove()
    map.value = null
    drawnItems.value = null
  }
})
</script>

<template>
  <el-card>
    <template #header>
      <div class="head">
        <div>
          <div class="title">责任区域</div>
          <div class="sub">共 {{ regionsCount }} 个</div>
        </div>
        <div class="actions">
          <el-button type="primary" @click="openCreate">新增区域</el-button>
        </div>
      </div>
    </template>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 12px" />

    <el-table :data="list" v-loading="loading" border style="width: 100%">
      <el-table-column prop="id" label="ID" width="90" />
      <el-table-column prop="name" label="名称" min-width="200" />
      <el-table-column label="范围" min-width="260">
        <template #default="{ row }">
          <span v-if="row.min_lon != null && row.min_lat != null && row.max_lon != null && row.max_lat != null">
            [{{ row.min_lon }}, {{ row.min_lat }}] ~ [{{ row.max_lon }}, {{ row.max_lat }}]
          </span>
          <span v-else class="muted">未配置</span>
        </template>
      </el-table-column>
      <el-table-column label="polygon_json" min-width="160">
        <template #default="{ row }">
          <el-tag v-if="row.polygon_json" type="success" size="small">已配置</el-tag>
          <el-tag v-else type="info" size="small">空</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="150" fixed="right">
        <template #default="{ row }">
          <el-button type="primary" size="small" plain style="margin-right: 8px" @click="openEdit(row)">
            编辑
          </el-button>
          <el-popconfirm
            title="删除区域会解除绑定的河湖长责任区域，确定删除？"
            confirm-button-text="删除"
            cancel-button-text="取消"
            @confirm="removeRegion(row)"
          >
            <template #reference>
              <el-button type="danger" size="small" plain>删除</el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>
  </el-card>

  <el-dialog v-model="dialogOpen" :title="dialogTitle" width="980px">
    <el-form label-position="top">
      <el-row :gutter="14">
        <el-col :span="7">
          <el-form-item label="名称">
            <el-input v-model="form.name" placeholder="例如：XX 河段" />
          </el-form-item>
          <el-row :gutter="12">
            <el-col :span="12">
              <el-form-item label="邮箱（可选）">
                <el-input v-model="form.email" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="电话（可选）">
                <el-input v-model="form.phone" />
              </el-form-item>
            </el-col>
          </el-row>

          <el-form-item label="区域多边形（polygon_json）">
            <el-input
              v-model="form.polygon_json"
              type="textarea"
              :rows="6"
              placeholder='例如：[[110.1,30.2],[110.2,30.3],[110.3,30.25]]'
            />
            <div class="hint">优先使用右侧地图绘制。你也可以直接粘贴/修改 JSON（格式：[[lon,lat],...]）。</div>
          </el-form-item>

          <el-row :gutter="12">
            <el-col :span="12">
              <el-form-item label="min_lon">
                <el-input-number v-model="form.min_lon" :controls="false" style="width: 100%" disabled />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="min_lat">
                <el-input-number v-model="form.min_lat" :controls="false" style="width: 100%" disabled />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="max_lon">
                <el-input-number v-model="form.max_lon" :controls="false" style="width: 100%" disabled />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="max_lat">
                <el-input-number v-model="form.max_lat" :controls="false" style="width: 100%" disabled />
              </el-form-item>
            </el-col>
          </el-row>

          <div style="margin-top: 6px">
            <el-button size="small" plain @click="_loadPolygonFromForm">从 JSON 回填到地图</el-button>
            <el-button size="small" plain type="danger" @click="_clearDrawn">清空区域</el-button>
          </div>
        </el-col>

        <el-col :span="17">
          <div class="mapWrap">
            <div class="mapHeader">
              <div class="mapTitle">地图绘制</div>
              <div class="mapSub">
                <span v-if="mapMode === 'drawing'">绘制中：单击添加点，点【结束绘制】完成。</span>
                <span v-else-if="mapMode === 'editing'">编辑中：拖拽顶点/边中点调整形状，点【完成编辑】应用。</span>
                <span v-else>开始绘制后可画不规则区域；完成后可进入编辑继续调整。</span>
              </div>
              <div class="mapActions">
                <el-button size="small" type="primary" @click="startDrawPolygon" :disabled="mapMode !== 'idle'">
                  开始绘制
                </el-button>
                <el-button size="small" @click="finishDrawPolygon" :disabled="mapMode !== 'drawing'">
                  结束绘制
                </el-button>
                <el-divider direction="vertical" />
                <el-button size="small" type="primary" plain @click="enterEditPolygon" :disabled="mapMode !== 'idle' || !hasPolygon">
                  进入编辑
                </el-button>
                <el-button size="small" @click="finishEditPolygon" :disabled="mapMode !== 'editing'">
                  完成编辑
                </el-button>
                <el-divider direction="vertical" />
                <el-button size="small" type="danger" plain @click="_clearDrawn" :disabled="mapMode === 'drawing' && !hasPolygon">
                  清空图形
                </el-button>
              </div>
            </div>
            <div ref="mapEl" class="map"></div>
          </div>
        </el-col>
      </el-row>
    </el-form>
    <template #footer>
      <el-button @click="dialogOpen = false">取消</el-button>
      <el-button type="primary" :loading="loading" @click="saveRegion">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.title {
  font-weight: 800;
}

.sub {
  margin-top: 2px;
  font-size: 12px;
  color: #6b7280;
}

.muted {
  color: #6b7280;
  font-size: 12px;
}

.mapWrap {
  border: 1px solid rgba(148, 163, 184, 0.35);
  border-radius: 12px;
  overflow: hidden;
  background: #fff;
}

.mapHeader {
  padding: 10px 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.35);
  background: linear-gradient(180deg, rgba(45, 212, 191, 0.14), rgba(255, 255, 255, 0));
}

.mapTitle {
  font-weight: 800;
}

.mapSub {
  margin-top: 2px;
  font-size: 12px;
  color: #6b7280;
}

.mapActions {
  margin-top: 10px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.map {
  height: 520px;
}

.hint {
  margin-top: 6px;
  font-size: 12px;
  color: #6b7280;
}
</style>
