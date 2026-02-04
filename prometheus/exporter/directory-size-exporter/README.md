# 概要
指定したディレクトリの容量を取得する自作のexporter

cdsl@monitoring-worker1:~$ sudo systemctl start directory-size-exporter.service 

設定変更
```
cdsl@monitoring-worker1:~$ sudo vi /etc/systemd/system/directory-size-exporter.service 
cdsl@monitoring-worker1:~$ sudo systemctl daemon-reload 
cdsl@monitoring-worker1:~$ sudo systemctl restart directory-size-exporter.service 
cdsl@monitoring-worker1:~$ sudo systemctl status directory-size-exporter.service 
```