<template>
  <div class="scan-page">
    <van-nav-bar title="扫码家访" left-arrow @click-left="$router.back()" />
    <div class="scan-tip">
      <van-icon name="scan" size="48" color="#667eea" />
      <p>请使用微信扫描学生上的二维码</p>
      <p class="sub-tip">扫码后将自动跳转到对应学生的家访页面</p>
    </div>
  </div>
</template>

<script setup>
</script>

<style scoped>
.scan-page { min-height: 100vh; background: #f7f8fa; }
.scan-tip { text-align: center; padding: 80px 20px; }
.scan-tip p { margin-top: 16px; font-size: 16px; color: #323233; }
.sub-tip { font-size: 13px !important; color: #969799 !important; margin-top: 8px !important; }
</style>
