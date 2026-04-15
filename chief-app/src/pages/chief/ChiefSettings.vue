<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

const NAV_KEY = 'tumugi_nav_provider'
const provider = ref<string>(localStorage.getItem(NAV_KEY) || 'amap')

const providerLabel = computed(() => {
  if (provider.value === 'amap') return '高德地图'
  if (provider.value === 'baidu') return '百度地图'
  if (provider.value === 'tencent') return '腾讯地图'
  return provider.value
})

const back = async () => {
  await router.push('/me')
}

const save = (v: string) => {
  provider.value = v
  localStorage.setItem(NAV_KEY, v)
}
</script>

<template>
  <div class="stack">
    <div class="card head">
      <button class="back" @click="back">←</button>
      <div>
        <div class="title">设置</div>
        <div class="desc">导航、上传等偏好设置</div>
      </div>
    </div>

    <div class="card">
      <div class="section-title">导航偏好</div>
      <div class="row">
        <div class="k">当前</div>
        <div class="v">{{ providerLabel }}</div>
      </div>

      <div class="seg">
        <button class="seg-btn" :class="{ active: provider === 'amap' }" @click="save('amap')">高德</button>
        <button class="seg-btn" :class="{ active: provider === 'baidu' }" @click="save('baidu')">百度</button>
        <button class="seg-btn" :class="{ active: provider === 'tencent' }" @click="save('tencent')">腾讯</button>
      </div>

      <div class="hint">当前导航按钮会优先按此偏好打开地图应用；未安装时会跳转网页导航。</div>
    </div>
  </div>
</template>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.card {
  background: #fff;
  border: 1px solid rgba(0, 0, 0, 0.06);
  border-radius: 14px;
  padding: 14px;
}

.head {
  display: flex;
  align-items: center;
  gap: 10px;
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

.desc {
  margin-top: 4px;
  color: #6b7280;
  font-size: 13px;
}

.section-title {
  font-weight: 900;
  color: #111827;
  margin-bottom: 10px;
}

.row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}

.k {
  color: #6b7280;
  font-size: 13px;
}

.v {
  color: #111827;
  font-weight: 700;
  font-size: 13px;
  text-align: right;
  max-width: 70%;
  word-break: break-word;
}

.seg {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 12px;
}

.seg-btn {
  height: 40px;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: #fff;
  font-weight: 900;
  color: #111827;
}

.seg-btn.active {
  border-color: rgba(75, 175, 160, 0.6);
  background: rgba(75, 175, 160, 0.14);
  color: #0f766e;
}

.hint {
  margin-top: 10px;
  font-size: 12px;
  color: #6b7280;
  line-height: 1.5;
}
</style>
