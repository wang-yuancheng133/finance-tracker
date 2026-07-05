#!/usr/bin/env python3
"""
Finance Tracker — NAS 部署脚本
用法: python scripts/deploy.py
"""

import os, sys, io, tarfile, time

NAS_USER = os.environ.get("NAS_USER", "")
NAS_HOST = os.environ.get("NAS_HOST", "")
NAS_PROJ = os.environ.get("NAS_PROJ", "/data/finance-tracker")
DEPLOY_DIRS = ["server", "dist", "nginx.conf", "Dockerfile", "docker-compose.yml"]
RESTART_CMD = "docker compose restart fapi nginx"

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_password():
    pw = os.environ.get("NAS_PASSWORD")
    if pw:
        return pw
    envf = os.path.join(PROJ, ".env.nas")
    if os.path.exists(envf):
        for line in open(envf, encoding="utf-8", errors="replace"):
            line = line.strip()
            if line.startswith("NAS_PASSWORD="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    print("[ERROR] 创建 .env.nas 文件，内容: NAS_PASSWORD=你的密码")
    sys.exit(1)


def tar_directory(path):
    buf = io.BytesIO()
    name = os.path.basename(path.rstrip("/\\"))
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        tar.add(path, arcname=name)
    return buf.getvalue()


def main():
    import paramiko

    PW = load_password()
    print(f"[deploy] 连接 {NAS_USER}@{NAS_HOST} ...")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(NAS_HOST, username=NAS_USER, password=PW, timeout=15)

    for dir_name in DEPLOY_DIRS:
        local_path = os.path.join(PROJ, dir_name)
        if not os.path.exists(local_path):
            print(f"[deploy] 跳过 {dir_name} (不存在)")
            continue

        print(f"[deploy] {dir_name}: 打包...")
        data = tar_directory(local_path)
        sftp = ssh.open_sftp()
        sftp.putfo(io.BytesIO(data), f"{NAS_PROJ}/{dir_name}.tar.gz")
        sftp.close()

        stdin, stdout, stderr = ssh.exec_command(
            f"cd {NAS_PROJ} && tar xzf {dir_name}.tar.gz && rm {dir_name}.tar.gz && echo OK",
            timeout=30,
        )
        out = stdout.read().decode(errors="replace")
        print(f"  {dir_name}: {out.strip() or 'OK'}")

    if RESTART_CMD:
        print(f"[deploy] 执行: {RESTART_CMD}")
        stdin, stdout, stderr = ssh.exec_command(
            f"cd {NAS_PROJ} && echo '{PW}' | sudo -S {RESTART_CMD} 2>&1",
            timeout=30,
        )
        out = stdout.read().decode(errors="replace")
        print(f"  {out.strip()[:200]}")

    time.sleep(2)
    ssh.close()
    print("[deploy] ========== 完成 ==========")


if __name__ == "__main__":
    main()
