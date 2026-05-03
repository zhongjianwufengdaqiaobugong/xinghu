<template>
  <router-view />
</template>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Helvetica Neue', 'PingFang SC', sans-serif; background: #f7f8fa; }

/* 全局错误提示样式 */
.error-toast.van-toast {
  background: #ee0a24 !important;
  color: #fff !important;
  font-size: 14px !important;
  padding: 10px 20px !important;
  border-radius: 8px !important;
  max-width: 80vw !important;
}
.warn-toast.van-toast {
  background: #ff976a !important;
  color: #fff !important;
  font-size: 14px !important;
  padding: 10px 20px !important;
  border-radius: 8px !important;
  max-width: 80vw !important;
}
</style>
