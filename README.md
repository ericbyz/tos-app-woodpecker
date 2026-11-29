# tos-app-woodpecker

将 [Woodpecker CI](https://github.com/woodpecker-ci/woodpecker)(Apache-2.0,
Docker Drone 社区分叉的轻量 CI)打包为 [铁威马 TOS](https://www.terra-master.com)
应用中心 **deb 类应用**(x86_64 + aarch64 双架构)。

| 项目 | 值 |
|---|---|
| 应用 ID | `woodpecker` |
| 应用形态 | deb 类 · open_path · 端口模式 |
| Web UI | `http://<NAS>:18254`(首次访问配置 forge OAuth:Gitea/Forgejo/GitHub/GitLab) |
| 架构 | server(UI/API/gRPC)+ agent(local 后端),两个 systemd 服务 |
| gRPC | `127.0.0.1:9000`(仅本机回环,agent 连接用) |
| agent | `WOODPECKER_BACKEND=local`——流水线以本机进程跑,无需 Docker |
| 数据目录 | `/var/lib/woodpecker`(sqlite 库 + agent 工作区) |
| 凭据 | `/etc/woodpecker/woodpecker.env`(agent gRPC secret,安装时生成,640) |
| 版本 | v3.21.0(见 [UPSTREAM](UPSTREAM) 锁定) |
| 许可证 | Apache-2.0(文本随包:`/usr/local/woodpecker/LICENSE`;打包层 MIT) |

## 构建与端口

```bash
./build.sh              # 双架构
python3 scripts/validate.py
```

- 18254:Web UI/API(已登记端口表)
- 9000:server gRPC,**仅监听 127.0.0.1**(agent 本机连接,不入对外端口表)
- 静态二进制,零依赖(GLIBC 审查:无 GLIBC 引用)
