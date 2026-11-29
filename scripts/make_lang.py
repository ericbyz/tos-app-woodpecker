#!/usr/bin/env python3
"""Generate woodpecker.lang for the TOS App Center (26 locales, English fill)."""
NAME_EN = "Woodpecker CI"
AUTHOR = "ericbyz"
DESC_EN = (
    "Simple, powerful self-hosted continuous integration: pipelines trigger "
    "from git commits (Gitea/Forgejo/GitHub/GitLab) and run as local "
    "processes on the NAS — no Docker required. Web UI at http://<NAS>:18254 "
    "with bundled sqlite (zero external database); agent included on the "
    "safe local backend over loopback. Pairs with a self-hosted git server. "
    "Packaged unmodified from upstream woodpecker-ci/woodpecker (Apache-2.0)."
)
NOTE_EN = "1. Repackaged upstream woodpecker-ci/woodpecker v3.21.0 (Apache-2.0) unmodified for TOS; UI port 18254; agent with local backend included."
NOTE_ZH = "1. 将上游 woodpecker-ci/woodpecker v3.21.0(Apache-2.0)原样封装为 TOS 应用;管理界面端口 18254;agent 以 local 后端随包附带。"

PRIMARY = [
    ("zh-cn", "Woodpecker 持续集成",
     "简单强大的自托管 CI:代码提交自动触发流水线(Gitea/Forgejo/GitHub/GitLab),"
     "流水线以本机进程方式在 NAS 上运行——无需 Docker。Web 界面 http://<NAS>:18254,"
     "内置 sqlite 零外部数据库;随包附带 agent(local 后端,仅本机回环通信)。"
     "与自建 git 服务器(如 Forgejo)搭配使用。上游原样封装(Apache-2.0)。"),
    ("zh-hk", "Woodpecker 持續集成",
     "簡單強大的自託管 CI:代碼提交自動觸發流水線(Gitea/Forgejo/GitHub/GitLab),"
     "流水線以本機進程方式在 NAS 上運行——無需 Docker。Web 界面 http://<NAS>:18254,"
     "內置 sqlite 零外部數據庫;隨包附帶 agent(local 後端,僅本機回環通信)。"
     "與自建 git 服務器(如 Forgejo)搭配使用。上游原樣封裝(Apache-2.0)。"),
]

ORDER = ["zh-cn", "zh-hk", "en-us", "ko-kr", "ja-jp", "de-de", "fr-fr", "it-it",
         "es-es", "hu-hu", "pl-pl", "tr-tr", "ru-ru", "pt-pt", "cs-cz", "da-dk",
         "nl-nl", "nb-no", "sv-se", "el-gr", "ro-ro", "th-th", "vi-vn", "id-id",
         "ar-sa", "he-il"]

NATIVE = {
    "ja-jp": "シンプルで強力なセルフホスト CI:git コミット(Gitea/Forgejo/GitHub/GitLab)でパイプラインが起動し、NAS 上でローカルプロセスとして実行 — Docker 不要。Web UI は http://<NAS>:18254、sqlite 内蔵で外部 DB 不要。agent は local バックエンドで同梱(ループバックのみ)。git サーバー(Forgejo など)と組み合わせ。上流無改修(Apache-2.0)。",
    "ko-kr": "간단하고 강력한 셀프호스트 CI: git 커밋(Gitea/Forgejo/GitHub/GitLab)으로 파이프라인이 트리거되어 NAS에서 로컬 프로세스로 실행 — Docker 불필요. 웹 UI http://<NAS>:18254, sqlite 내장, 외부 DB 불필요. agent 는 local 백엔드로 포함(루프백 전용). git 서버(Forgejo 등)와 연동. 업스트림 무수정 패키징(Apache-2.0).",
    "de-de": "Einfaches, leistungsfähiges Self-hosted-CI: Pipelines werden durch Git-Commits (Gitea/Forgejo/GitHub/GitLab) ausgelöst und als lokale Prozesse auf dem NAS ausgeführt — kein Docker nötig. Web-UI unter http://<NAS>:18254, mitgebundenes sqlite, keine externe Datenbank. Agent mit lokalem Backend enthalten (nur Loopback). Passt zu einem selbst gehosteten Git-Server (z. B. Forgejo). Upstream unverändert (Apache-2.0).",
    "fr-fr": "CI auto-hébergée simple et puissante : les pipelines se déclenchent à chaque commit git (Gitea/Forgejo/GitHub/GitLab) et s'exécutent en processus locaux sur le NAS — sans Docker. Interface web http://<NAS>:18254, sqlite intégré, aucune base externe. Agent inclus avec backend local (loopback uniquement). Se marie avec un serveur git auto-hébergé (ex. Forgejo). Amont intact (Apache-2.0).",
    "es-es": "CI autoalojado simple y potente: los pipelines se activan con cada commit de git (Gitea/Forgejo/GitHub/GitLab) y se ejecutan como procesos locales en el NAS — sin Docker. Interfaz web en http://<NAS>:18254, sqlite integrado, sin base de datos externa. Agente incluido con backend local (solo loopback). Combina con un servidor git autoalojado (p. ej. Forgejo). Upstream intacto (Apache-2.0).",
    "ru-ru": "Простая и мощная self-hosted CI: пайплайны запускаются от git-коммитов (Gitea/Forgejo/GitHub/GitLab) и выполняются как локальные процессы на NAS — без Docker. Веб-интерфейс http://<NAS>:18254, встроенный sqlite, внешняя БД не нужна. Агент включён с локальным бэкендом (только loopback). Хорошо сочетается с собственным git-сервером (например Forgejo). Оригинал без изменений (Apache-2.0).",
}

def main(out_path):
    lines = []
    for loc in ORDER:
        name, desc = NAME_EN, NATIVE.get(loc, DESC_EN)
        for l, n, d in PRIMARY:
            if l == loc:
                name, desc = n, d
                break
        note = NOTE_ZH if loc in ("zh-cn", "zh-hk") else NOTE_EN
        lines += [f"[{loc}]", f'name = "{name}"', f'auth = "{AUTHOR}"',
                  f'descript = "{desc}"', f'note = "{note}"', ""]
    open(out_path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print("wrote", out_path, len(ORDER), "locales")

if __name__ == "__main__":
    main("woodpecker.lang")
