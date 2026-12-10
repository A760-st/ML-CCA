# AWS EC2 deployment guide

## Status

The application can be hosted on a Linux EC2 instance using the existing
Streamlit entry point. This guide prepares a service unit and health check; no
EC2 resource was created or deployed. Size the CPU instance from measured
memory, CPU, YOLO load time, and concurrent-user needs before choosing a type.
No GPU is required for the existing YOLOv8n CPU workflow.

## Secure deployment outline

1. Launch an Ubuntu LTS instance in a reviewed VPC/subnet. Use a restricted
   security group. Expose HTTPS through a TLS-terminating load balancer or
   reverse proxy; avoid exposing Streamlit directly to the public internet.
2. Attach a least-privilege IAM instance profile. Do not place access keys on
   disk. Keep RDS private and allow its security group ingress only from the
   application security group. Require TLS for PostgreSQL.
3. Install Python 3.11, Git, and project requirements. Clone the approved
   repository revision into `/opt/smartfulfill` and create a virtual environment.
   Keep `.env`, certificates, and secret files out of the repository and image.
4. Copy `.env.example` into an appropriately permissioned external environment
   file, choose only the services actually configured, and set the `EnvironmentFile`
   path in `deploy/smartfulfill.service`.
5. Install the service unit, start it, then run `deploy/healthcheck.sh`.

Example host setup commands (run only after preparing an instance):

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip git
sudo mkdir -p /opt/smartfulfill
sudo useradd --system --home-dir /opt/smartfulfill --shell /usr/sbin/nologin smartfulfill
sudo chown "$USER":"$USER" /opt/smartfulfill
cd /opt/smartfulfill
python3 -m venv .venv
.venv/bin/python scripts/install_requirements.py
sudo chown -R smartfulfill:smartfulfill /opt/smartfulfill
```

Install and operate the service:

Before enabling the service, create the protected environment file and
writable Streamlit configuration directory:

- Install /opt/smartfulfill/.streamlit with owner smartfulfill, group
  smartfulfill, and mode 0750.
- Create /etc/smartfulfill with mode 0750.
- Copy .env.example to /etc/smartfulfill/smartfulfill.env with mode 0600, then
  edit it using sudoedit. Set APP_ENV=aws and only configure services already
  reviewed; do not put secrets in the repository.

```bash
sudo install -m 0644 deploy/smartfulfill.service /etc/systemd/system/smartfulfill.service
sudo systemctl daemon-reload
sudo systemctl enable --now smartfulfill
sudo systemctl status smartfulfill
journalctl -u smartfulfill -f
sh deploy/healthcheck.sh http://127.0.0.1:8501/_stcore/health
```

The unit restarts on process failure and writes logs to journald. Local SQLite
must be on persistent storage with restricted permissions and regular backups;
for multi-instance/cloud use, do not put SQLite on shared network storage.
Streamlit Community Cloud and local startup remain unchanged.

## Health, restart, and rollback

Streamlit exposes `/_stcore/health` on the server. The supplied script checks
that endpoint. Restart with `sudo systemctl restart smartfulfill`; view recent
logs using `journalctl -u smartfulfill -n 200 --no-pager`. To roll back, stop
the service, check out the last approved application revision, reinstall its
locked/compatible requirements, and restart. Back up the SQLite file before
any update; no startup path should delete or replace it.

This is deployment-ready guidance, not a live deployment. IAM policies, TLS,
network reachability, memory requirements, restart behavior, and actual EC2
health have not been verified against AWS.
