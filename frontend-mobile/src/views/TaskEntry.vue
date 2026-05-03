<template>
  <div class="entry-page">
    <div class="entry-header">
      <div class="cube-wrapper">
        <div class="cube">
          <div class="face front"></div>
          <div class="face back"></div>
          <div class="face top"></div>
          <div class="face bottom"></div>
          <div class="face left"></div>
          <div class="face right"></div>
          <div class="red-bean"></div>
        </div>
        <div class="cube-glow"></div>
      </div>
      <h1>星护</h1>
    </div>
    <van-loading v-if="loading" size="36px" style="text-align:center;margin-top:40px" />
    <div v-else-if="taskInfo" class="task-info-card">
      <van-cell-group inset>
        <van-cell title="任务名称" :value="taskInfo.title" />
        <van-cell title="任务类型" :value="taskInfo.task_type === 'register' ? '首次建档' : '学生家访'" />
        <van-cell title="任务状态">
          <template #value>
            <van-tag :type="taskInfo.status === 'active' ? 'warning' : 'default'">
              {{ taskInfo.status === 'active' ? '进行中' : '已结束' }}
            </van-tag>
          </template>
        </van-cell>
      </van-cell-group>
    </div>
    <div class="spacer"></div>
    <div v-if="taskInfo" class="btn-area">
      <van-button type="primary" block round size="large" @click="goLogin" :disabled="taskInfo.status !== 'active'">
        {{ taskInfo.status === 'active' ? '进入任务' : '任务已结束' }}
      </van-button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '../api'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const taskInfo = ref(null)
const orgCode = route.params.orgCode
const taskId = route.params.taskId

async function loadTask() {
  try {
    taskInfo.value = await api.get(`/mobile/${orgCode}/tasks/${taskId}/info`)
  } catch (e) { /* handled */ }
  loading.value = false
}

function goLogin() {
  router.push(`/login/${orgCode}/${taskId}`)
}

onMounted(loadTask)
</script>

<style scoped>
.entry-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #667eea 0%, #764ba2 55%, #9b6dcd 75%, #c4a0e8 90%, #f0eaf7 100%);
}
.entry-header { text-align: center; padding: 12vh 20px 20px; color: #fff; flex-shrink: 0; }
.entry-header h1 { font-size: 26px; margin-bottom: 8px; }
.task-info-card { margin: 0 16px; flex-shrink: 0; }
.spacer { flex: 1; min-height: 20px; }
.btn-area { padding: 0 36px 10vh; flex-shrink: 0; }

/* Sci-fi 3D Cube */
.cube-wrapper {
  position: relative;
  width: 120px; height: 120px;
  margin: 0 auto 18px;
  perspective: 400px;
}
.cube {
  width: 80px; height: 80px;
  position: absolute; top: 20px; left: 20px;
  transform-style: preserve-3d;
  animation: cubeRotate 8s linear infinite;
}
.face {
  position: absolute; width: 80px; height: 80px;
  border: 1.5px solid rgba(255,255,255,0.55);
  background: rgba(255,255,255,0.08);
  backdrop-filter: blur(2px);
  box-shadow: inset 0 0 12px rgba(160,200,255,0.15);
}
.front  { transform: translateZ(40px); }
.back   { transform: rotateY(180deg) translateZ(40px); }
.top    { transform: rotateX(90deg) translateZ(40px); }
.bottom { transform: rotateX(-90deg) translateZ(40px); }
.left   { transform: rotateY(-90deg) translateZ(40px); }
.right  { transform: rotateY(90deg) translateZ(40px); }

/* Red bean - parkour cat style */
.red-bean {
  position: absolute;
  width: 10px; height: 10px;
  background: radial-gradient(circle at 35% 35%, #ff6b6b, #c0392b);
  border-radius: 50%;
  box-shadow: 0 0 6px rgba(255,80,80,0.7), 0 0 12px rgba(255,50,50,0.3);
  animation: parkourX 3.7s cubic-bezier(.2,.8,.3,1) infinite,
             parkourY 2.9s cubic-bezier(.3,.9,.2,1) infinite,
             parkourZ 4.3s cubic-bezier(.25,.7,.35,1) infinite;
}
@keyframes parkourX {
  0%   { left: 8px; }
  8%   { left: 62px; }
  15%  { left: 58px; }
  23%  { left: 5px; }
  30%  { left: 6px; }
  42%  { left: 65px; }
  55%  { left: 35px; }
  62%  { left: 10px; }
  70%  { left: 58px; }
  80%  { left: 16px; }
  90%  { left: 52px; }
  100% { left: 8px; }
}
@keyframes parkourY {
  0%   { top: 12px; }
  12%  { top: 62px; }
  18%  { top: 58px; }
  28%  { top: 6px; }
  40%  { top: 10px; }
  48%  { top: 58px; }
  58%  { top: 32px; }
  68%  { top: 65px; }
  78%  { top: 5px; }
  88%  { top: 48px; }
  100% { top: 12px; }
}
@keyframes parkourZ {
  0%   { transform: translateZ(0px) scale(1); }
  10%  { transform: translateZ(30px) scale(1.2); }
  20%  { transform: translateZ(-16px) scale(0.88); }
  35%  { transform: translateZ(32px) scale(1.25); }
  45%  { transform: translateZ(-24px) scale(0.82); }
  55%  { transform: translateZ(12px) scale(1.08); }
  65%  { transform: translateZ(-32px) scale(0.78); }
  80%  { transform: translateZ(24px) scale(1.15); }
  90%  { transform: translateZ(-8px) scale(0.92); }
  100% { transform: translateZ(0px) scale(1); }
}

.cube-glow {
  position: absolute; top: 15px; left: 15px;
  width: 90px; height: 90px; border-radius: 50%;
  background: radial-gradient(circle, rgba(160,200,255,0.35) 0%, transparent 70%);
  animation: glowPulse 3s ease-in-out infinite;
  pointer-events: none;
}
@keyframes cubeRotate {
  0%   { transform: rotateX(-25deg) rotateY(0deg); }
  100% { transform: rotateX(-25deg) rotateY(360deg); }
}
@keyframes glowPulse {
  0%, 100% { opacity: 0.6; transform: scale(1); }
  50%      { opacity: 1; transform: scale(1.15); }
}
</style>
