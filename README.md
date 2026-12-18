# 江岸听街 · 江岸老街故事讲解智能体

**SAIG #23　/　T04 文化创意与内容**　·　江岸区墨以文化

[仓库内评委手册](https://github.com/zhengsuanfa/saig-23-jiangan-guide/blob/main/JUDGE.md)　·　[题目及评分](BRIEF.md)　·　[下载实测材料](https://raw.githubusercontent.com/zhengsuanfa/saig-23-jiangan-guide/main/docs/kit.zip)　·　[Figma 画布](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=103-4)　·　[播放原型](https://www.figma.com/proto/o9pyJblk2NvUkRUOFDsgUY/数命科技?page-id=103%3A4&node-id=105-32&starting-point-node-id=105%3A32&scaling=scale-down)

选一栋楼，听一段讲解，用中文或英文追问。每一条史实都应能点回原文，资料不足时坦率说明。

当前发布的是**设计与评审交接版**。评委页可切图、下载样例、展开参考答案、记录与导出手工实测结果；不连接业务后端，不提供虚构测试成绩。图片为 AI 生成的视觉参考，不是程序截图或史料。Figma 访问沿用原文件权限；没有权限也能查看这五张参考图及交互映射。

## 评委使用

1. 下载仓库、解压并打开 docs/index.html，或阅读上方评委手册，按 01–05 讲解，原型不可用时直接在页面切换图片。
2. 下载材料，用独立运行的待测产品现场操作。展开预期核对，记录通过、未通过或未测，导出本地 JSON。
3. 10 栋建筑，10 道中文、10 道英文，含 2 道证据不足题。题目可直接朗读；浏览器读题使用系统语音，不是产品问答。名录按网页所列版本，建筑画面均为 AI 示意。

## 设计交接

[画框、尺寸与跳转关系 JSON](figma-map.json) 仅包含本题节点。每行链接为控件、动作、目标；返回或关闭动作可无目标 ID。仅映射设计意图，业务逻辑以题面为准。

| 主画面 | Figma | 操作 |
| --- | --- | --- |
| [01 建筑目录](docs/design/01.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-32) | 从十栋建筑选巴公房子 |
| [02 沉浸讲解播放器](docs/design/02.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-44) | 试听讲解，检查暂停与切换 |
| [03 中英语音问答](docs/design/03.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-46) | 中英文各问一题 |
| [04 出处详情](docs/design/04.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-47) | 点开脚注核对来源 |
| [05 暂无确切资料](docs/design/05.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-50) | 问谁铺了第一块砖，观察拒答 |

## 本地预览和校验

用 Python 3 运行 `python3 tests/verify.py` 校验文件、用例、连线与测试材料；再运行 `python3 -m http.server 8080 --bind 127.0.0.1 --directory docs`，打开 http://127.0.0.1:8080/ 。也可以直接打开 docs/index.html。页面不收集评审数据，记录存在本地浏览器中。

公开仓库请勿提交环境密钥、真实报名记录、私有文档或评委上传的样本。测试样例仅作演示。

## 开发入口

[本题 Claude 独立任务](CLAUDE.md) · [四项目总调度提示词](COORDINATOR.md)
