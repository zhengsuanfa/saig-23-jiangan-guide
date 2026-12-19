# 讲解页声场动效（three.js）

| 项 | 值 |
|---|---|
| 依赖 | `three` 0.187.0（MIT 许可，`frontend/node_modules/three/LICENSE`）；开发依赖 `@types/three` 0.187.0（MIT） |
| 加载方式 | 仅讲解页挂载 `SoundField` 时动态 `import('./three-lite')`；`three-lite.ts` 只再导出用到的 9 个类，便于摇树 |
| 主包增量 | `index-*.js` 246,406 → 252,889 字节（+6,483），gzip 79,831 → 82,520（+2,689）；CSS +0.7 KB |
| 按需分包 | `three-lite-*.js` 517,426 字节，gzip 127,212（未摇树时为 753 KB / gzip 193 KB）；目录页、问答页、评委页不下载（E2E M01、M03 验证） |
| 功耗 | 只在“讲解正在播放 + 页面可见 + 动效开”时出帧；约 30 fps；像素比上限 1.5；640 个点、单个绘制调用；暂停后画一帧空白即停 |
| 降级 | `prefers-reduced-motion`、无 WebGL、加载失败、上下文丢失 → 静态 SVG 声环；“动效 开/关”按钮（`aria-pressed`，本地记住） |
| 不干扰 | 容器 `pointer-events: none`、`aria-hidden`，画布 `tabIndex=-1`；不接入音频（由播放状态与进度驱动），不影响播放与录音 |
| 释放 | 卸载时取消帧循环、断开 ResizeObserver、释放几何体/材质/渲染器并 `forceContextLoss()`（E2E M05 验证收到 `webglcontextlost`） |

截图（真实 Chrome、讲解播放中，`frontend/tools/motion-evidence.mjs` 拍摄，浏览器报错 0）：`narration-426.png`、`-390`、`-375`、`-320`、`-1280`、`-1440`，以及减少动态效果时的静态降级 `narration-426-reduced-motion.png`。各宽度均无横向溢出（`log.json`）。

E2E：`frontend/e2e/motion.spec.ts` M01–M05（按需加载、播放才运行、切后台/暂停/关闭即停、不挡点击与焦点、减少动态效果降级、无 WebGL 降级、离开页面释放上下文）。
