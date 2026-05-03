import { createApp } from 'vue'
import { Lazyload } from 'vant'
import 'vant/lib/index.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)
app.use(router)
app.use(Lazyload)
app.mount('#app')
