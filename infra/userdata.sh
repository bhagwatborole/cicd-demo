#!/bin/bash
set -eux
dnf install -y amazon-cloudwatch-agent
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="--disable traefik" sh -
cat > /opt/cw.json <<'JSON'
{"logs":{"logs_collected":{"files":{"collect_list":[
 {"file_path":"/var/log/pods/default_web-*/web/*.log","log_group_name":"/cicd-demo/app","log_stream_name":"{instance_id}"}
]}}}}
JSON
/opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a fetch-config -m ec2 -s -c file:/opt/cw.json
