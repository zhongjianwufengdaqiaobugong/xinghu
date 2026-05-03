<template>
  <router-view />
</template>

<style>
:root {
  --el-font-size-extra-large: 22px;
  --el-font-size-large: 20px;
  --el-font-size-medium: 18px;
  --el-font-size-base: 16px;
  --el-font-size-small: 15px;
  --el-font-size-extra-small: 14px;
}
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; background: #f3f2ef; font-size: 16px; }
.el-card { background: #fdfcfa; }
.el-table { --el-table-bg-color: #fdfcfa; --el-table-tr-bg-color: #fdfcfa; --el-table-header-bg-color: #f3f2ef; font-size: 15px; }
.el-table .el-table__header th { font-size: 15px; }
.el-table--striped .el-table__body tr.el-table__row--striped td.el-table__cell { background: #f9f8f5; }
.el-drawer { background: #f7f6f3; }
</style>
