<template>
  <div class="interactive-page" :class="bgClass">
    <!-- 顶部进度条 -->
    <div class="top-bar">
      <div class="quit-btn" @click="handleQuit">
        <van-icon name="cross" size="20" color="#999" />
      </div>
      <div class="progress-track">
        <div class="progress-fill" :style="{ width: progressPercent + '%' }"></div>
      </div>
      <div class="progress-label">{{ currentIndex + 1 }}/{{ items.length }}</div>
    </div>

    <!-- 鼓励弹窗 -->
    <transition name="cheer">
      <div v-if="showCheer" class="cheer-overlay" @click="dismissCheer">
        <div class="cheer-card">
          <div class="cheer-emoji">{{ cheerEmoji }}</div>
          <div class="cheer-text">{{ cheerText }}</div>
        </div>
      </div>
    </transition>

    <!-- 题目区域 -->
    <div class="question-area">
      <transition :name="slideDirection" mode="out-in">
        <div class="question-content" :key="currentIndex">
          <div class="question-number">第 {{ currentIndex + 1 }} 题</div>
          <div class="question-text-main">{{ currentItem.question }}</div>
        </div>
      </transition>
    </div>

    <!-- 表情选择区域 -->
    <div class="emoji-area">
      <div class="emoji-row">
        <div v-for="opt in emojiOptions" :key="opt.score"
          class="emoji-btn" :class="{ selected: localAnswers[currentItem.id] === opt.score }"
          @click="selectEmoji(opt.score)">
          <span class="emoji-face">{{ opt.emoji }}</span>
          <span class="emoji-label">{{ opt.label }}</span>
        </div>
      </div>
    </div>

    <!-- 底部导航 -->
    <div class="bottom-nav">
      <van-button v-if="currentIndex > 0" plain round size="small" @click="goPrev" style="min-width:80px">
        上一题
      </van-button>
      <div v-else style="min-width:80px"></div>
      <van-button v-if="currentIndex < items.length - 1"
        type="primary" round size="small" :disabled="localAnswers[currentItem.id] === undefined"
        @click="goNext" style="min-width:80px">
        下一题
      </van-button>
      <van-button v-else type="primary" round size="small"
        :disabled="unansweredCount > 0" @click="finishAll" style="min-width:100px">
        {{ unansweredCount > 0 ? `还剩${unansweredCount}题` : '完成！' }}
      </van-button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { showConfirmDialog } from 'vant'

const props = defineProps({
  items: { type: Array, required: true },
  studentName: { type: String, default: '' },
})
const emit = defineEmits(['complete', 'quit'])

const currentIndex = ref(0)
const localAnswers = ref({})
const showCheer = ref(false)
const cheerEmoji = ref('')
const cheerText = ref('')
const slideDirection = ref('slide-left')

const currentItem = computed(() => props.items[currentIndex.value] || {})
const progressPercent = computed(() => props.items.length > 0 ? Math.round((currentIndex.value + 1) / props.items.length * 100) : 0)
const unansweredCount = computed(() => props.items.filter(i => localAnswers.value[i.id] === undefined).length)

// 背景色随进度变化
const bgClass = computed(() => {
  const p = progressPercent.value
  if (p < 33) return 'bg-stage-1'
  if (p < 66) return 'bg-stage-2'
  return 'bg-stage-3'
})

// 根据题目类别决定表情方向
// 风险题: 高分=差 → 😄(1从不)...😢(5总是)
// 韧性题: 高分=好 → 😢(1完全没有)...😄(5充分)
const emojiOptions = computed(() => {
  const item = currentItem.value
  if (item.category === 'risk') {
    return [
      { score: 1, emoji: '😄', label: '从不' },
      { score: 2, emoji: '😊', label: '偶尔' },
      { score: 3, emoji: '😐', label: '有时' },
      { score: 4, emoji: '😟', label: '经常' },
      { score: 5, emoji: '😢', label: '总是' },
    ]
  }
  return [
    { score: 1, emoji: '😢', label: '完全没有' },
    { score: 2, emoji: '😟', label: '很少' },
    { score: 3, emoji: '😐', label: '一般' },
    { score: 4, emoji: '😊', label: '较多' },
    { score: 5, emoji: '😄', label: '充分' },
  ]
})

// 鼓励消息池
const cheerMessages = [
  { emoji: '🌟', text: '太棒了！继续加油！' },
  { emoji: '💪', text: '你做得真好！' },
  { emoji: '🎉', text: '又完成了几道题！' },
  { emoji: '⭐', text: '真厉害！快到了！' },
  { emoji: '🏆', text: '坚持住，马上就好！' },
  { emoji: '🦸', text: '你是小英雄！' },
  { emoji: '🌈', text: '每一步都很重要！' },
]

function selectEmoji(score) {
  localAnswers.value = { ...localAnswers.value, [currentItem.value.id]: score }
  // 选中后自动跳下一题（短暂延迟以显示选中效果）
  if (currentIndex.value < props.items.length - 1) {
    setTimeout(() => goNext(), 350)
  }
}

function goNext() {
  if (currentIndex.value >= props.items.length - 1) return
  slideDirection.value = 'slide-left'
  currentIndex.value++
  maybeCheer()
}

function goPrev() {
  if (currentIndex.value <= 0) return
  slideDirection.value = 'slide-right'
  currentIndex.value--
}

function maybeCheer() {
  // 每 5 题鼓励一次
  const idx = currentIndex.value
  if (idx > 0 && idx % 5 === 0) {
    const msg = cheerMessages[Math.floor(Math.random() * cheerMessages.length)]
    cheerEmoji.value = msg.emoji
    const remaining = props.items.length - idx
    cheerText.value = msg.text + `\n还剩 ${remaining} 题`
    showCheer.value = true
    setTimeout(() => { showCheer.value = false }, 2000)
  }
}

function dismissCheer() { showCheer.value = false }

function finishAll() {
  if (unansweredCount.value > 0) return
  emit('complete', localAnswers.value)
}

async function handleQuit() {
  const answered = Object.keys(localAnswers.value).length
  try {
    await showConfirmDialog({
      title: '确认退出',
      message: answered > 0 ? `已完成 ${answered}/${props.items.length} 题互动问答，退出后已答内容会保留。` : '确定退出互动问答？',
    })
    emit('quit', localAnswers.value)
  } catch { /* cancelled */ }
}
</script>

<style scoped>
.interactive-page {
  position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 1000;
  display: flex; flex-direction: column;
  transition: background 0.6s ease;
}
.bg-stage-1 { background: linear-gradient(180deg, #e0f2ff 0%, #f0faff 50%, #fff 100%); }
.bg-stage-2 { background: linear-gradient(180deg, #e8f5e9 0%, #f1f8e9 50%, #fff 100%); }
.bg-stage-3 { background: linear-gradient(180deg, #fff3e0 0%, #fff8e1 50%, #fff 100%); }

/* 顶部进度条 */
.top-bar {
  display: flex; align-items: center; gap: 12px;
  padding: 12px 16px; padding-top: max(12px, env(safe-area-inset-top));
}
.quit-btn { width: 32px; height: 32px; display: flex; align-items: center; justify-content: center; cursor: pointer; }
.progress-track { flex: 1; height: 8px; background: rgba(0,0,0,0.08); border-radius: 4px; overflow: hidden; }
.progress-fill { height: 100%; background: linear-gradient(90deg, #1989fa, #07c160); border-radius: 4px; transition: width 0.4s ease; }
.progress-label { font-size: 13px; color: #646566; font-weight: 600; min-width: 36px; text-align: right; }

/* 题目区域 */
.question-area { flex: 1; display: flex; align-items: center; justify-content: center; padding: 24px; overflow: hidden; }
.question-content { text-align: center; max-width: 320px; }
.question-number { font-size: 14px; color: #969799; margin-bottom: 12px; font-weight: 600; }
.question-text-main { font-size: 20px; font-weight: 700; color: #323233; line-height: 1.5; }

/* 表情选择区域 */
.emoji-area { padding: 0 16px 12px; }
.emoji-row { display: flex; justify-content: center; gap: 10px; }
.emoji-btn {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  width: 60px; height: 80px; border-radius: 16px;
  background: rgba(255,255,255,0.8); border: 2px solid transparent;
  cursor: pointer; transition: all 0.2s ease;
  -webkit-tap-highlight-color: transparent;
}
.emoji-btn:active { transform: scale(0.92); }
.emoji-btn.selected { border-color: #1989fa; background: #e8f4ff; transform: scale(1.08); box-shadow: 0 4px 12px rgba(25,137,250,0.2); }
.emoji-face { font-size: 32px; line-height: 1; }
.emoji-label { font-size: 11px; color: #646566; margin-top: 4px; }
.emoji-btn.selected .emoji-label { color: #1989fa; font-weight: 600; }

/* 底部导航 */
.bottom-nav {
  display: flex; justify-content: space-between; align-items: center;
  padding: 12px 24px; padding-bottom: max(12px, env(safe-area-inset-bottom));
}

/* 动画: 左滑 */
.slide-left-enter-active, .slide-left-leave-active { transition: all 0.25s ease; }
.slide-left-enter-from { opacity: 0; transform: translateX(60px); }
.slide-left-leave-to { opacity: 0; transform: translateX(-60px); }

/* 动画: 右滑 */
.slide-right-enter-active, .slide-right-leave-active { transition: all 0.25s ease; }
.slide-right-enter-from { opacity: 0; transform: translateX(-60px); }
.slide-right-leave-to { opacity: 0; transform: translateX(60px); }

/* 鼓励弹窗 */
.cheer-overlay {
  position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 2000;
  display: flex; align-items: center; justify-content: center;
  background: rgba(0,0,0,0.3);
}
.cheer-card {
  background: #fff; border-radius: 20px; padding: 32px 40px;
  text-align: center; box-shadow: 0 8px 32px rgba(0,0,0,0.15);
}
.cheer-emoji { font-size: 56px; margin-bottom: 12px; animation: cheer-pop 0.4s ease; }
@keyframes cheer-pop {
  0% { transform: scale(0.3); opacity: 0; }
  60% { transform: scale(1.2); }
  100% { transform: scale(1); opacity: 1; }
}
.cheer-text { font-size: 18px; font-weight: 700; color: #323233; white-space: pre-line; line-height: 1.6; }

.cheer-enter-active { transition: opacity 0.2s; }
.cheer-leave-active { transition: opacity 0.3s; }
.cheer-enter-from, .cheer-leave-to { opacity: 0; }
</style>
