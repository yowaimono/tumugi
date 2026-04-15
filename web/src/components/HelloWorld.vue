<script setup lang="ts">
defineProps<{ msg: string }>()
</script>

<template>
  <section class="hello">
    <h2>{{ msg }}</h2>
    <p>管理端能力已迁移到后台页面，这里保留一个最小演示组件用于通过类型检查。</p>
  </section>
</template>

<style scoped>
.hello {
  padding: 24px;
  border-radius: 16px;
  background: #ffffff;
  border: 1px solid #e5e7eb;
}

h2 {
  margin: 0 0 8px;
}

p {
  margin: 0;
  color: #6b7280;
}
</style>
