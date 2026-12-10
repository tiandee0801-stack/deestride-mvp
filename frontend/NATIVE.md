# DeeStride 本机 App 预览

Capacitor 8.6.3 项目位于 `ios/` 和 `android/`。开发标识为 `app.deestride.preview`。预览使用打包内的静态资源，原生启动后打开三个训练营的公开页面。Web 继续使用原有业务入口和 Cookie 会话。

## 同步本机资源

使用 Node.js 22.12 或更新版本，在本目录运行：

```sh
npm ci
npm run native:sync
```

同步将构建结果复制到两个原生工程。静态资源副本由同步命令生成，原生工程和资源图标保留为源码。

## 原生编译条件

- iOS 工程使用 Swift Package Manager。原生编译需要完整的 Xcode。工程设置的运行系统最低版本为 iOS 15。
- Android 工程包含 Gradle wrapper，编译使用 Java 21 和 Android SDK API 36。运行系统最低 API 为 24。
- 当前机器只有 Command Line Tools，缺少完整 Xcode、Android SDK 和 Java 运行时。本机验收覆盖 Web 构建和两个工程的资源同步。

本机 App 只读预览的下一步是真机编译和验收。开通 App 学员登录与交付功能前，需要验证 iOS Keychain 和 Android Keystore 凭证保存、HTTPS API 会话撤销、私密视频上传和回放。发布使用的包标识与签名另行确认。
