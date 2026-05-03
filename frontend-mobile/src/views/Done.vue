<template>
  <div class="done-page">
    <div class="done-content">
      <van-icon name="checked" size="64" color="#07c160" />
      <h2>操作完成</h2>
      <p>您的提交已成功，请等待管理员审核</p>
    </div>
  </div>
</template>

<style scoped>
.done-page { min-height: 100vh; display: flex; align-items: center; justify-content: center; background: #f7f8fa; }
.done-content { text-align: center; }
.done-content h2 { margin-top: 16px; color: #323233; }
.done-content p { margin-top: 8px; color: #969799; font-size: 14px; }
</style>
