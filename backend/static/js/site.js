/* === site.js — 码上就好官网公共脚本 === */

(function () {
  'use strict';

  /* --- 导航栏滚动变色 --- */
  var header = document.querySelector('.site-header');
  if (header) {
    window.addEventListener('scroll', function () {
      header.classList.toggle('scrolled', window.scrollY > 50);
    }, { passive: true });
    // 非首页默认 scrolled 样式（产品详情页等有自己的 hero 但不需要透明导航）
    if (!document.querySelector('.hero')) {
      header.classList.add('scrolled');
    }
  }

  /* --- Hamburger 菜单 --- */
  var hamburger = document.querySelector('.hamburger');
  var navLinks = document.querySelector('.nav-links');
  if (hamburger && navLinks) {
    hamburger.addEventListener('click', function () {
      navLinks.classList.toggle('open');
    });
    // 点击导航项后关闭菜单
    navLinks.querySelectorAll('a').forEach(function (a) {
      a.addEventListener('click', function () {
        navLinks.classList.remove('open');
      });
    });
  }

  /* --- 平滑滚动（锚点链接） --- */
  document.querySelectorAll('a[href^="#"]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      var id = this.getAttribute('href');
      if (id.length < 2) return;
      var target = document.querySelector(id);
      if (target) {
        e.preventDefault();
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

  /* --- 滚动入场动画 --- */
  var animEls = document.querySelectorAll('[data-animate]');
  if (animEls.length > 0 && 'IntersectionObserver' in window) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.15 });
    animEls.forEach(function (el) { observer.observe(el); });
  } else {
    // Fallback: show all
    animEls.forEach(function (el) { el.classList.add('visible'); });
  }

  /* --- AI 聊天气泡 --- */
  var chatFab = document.querySelector('.chat-fab');
  var chatWindow = document.querySelector('.chat-window');
  var chatClose = document.querySelector('.chat-close');
  var chatIframe = chatWindow ? chatWindow.querySelector('iframe') : null;
  var chatLoaded = false;

  function toggleChat() {
    if (!chatWindow) return;
    var isOpen = chatWindow.classList.toggle('open');
    // 懒加载：首次打开时才设置 iframe src
    if (isOpen && !chatLoaded && chatIframe) {
      chatIframe.src = '/chat';
      chatLoaded = true;
    }
  }

  if (chatFab) chatFab.addEventListener('click', toggleChat);
  if (chatClose) chatClose.addEventListener('click', function () {
    chatWindow.classList.remove('open');
  });

})();
