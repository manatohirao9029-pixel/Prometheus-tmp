#!/bin/bash

# ===== 設定 =====
PROM_URL="http://monitoring-master-ml:30900"
PROM_LOG="/home/monitoring/Prometheus-tmp-cdsl/prometheus/prometheus.log"
PROM_CONFIG="/home/monitoring/Prometheus-tmp-cdsl/prometheus/prometheus.yml"
QUERY="up"
TMP_LOG="/tmp/prom_remote_check.log"

echo "=== Prometheus remote_read 接続テスト ==="
echo "Prometheus URL: $PROM_URL"
echo "Query: $QUERY"
echo "---------------------------------------"

# クエリ送信
curl -s "${PROM_URL}/api/v1/query?query=${QUERY}" -o $TMP_LOG

# ステータス確認
if grep -q '"status":"success"' "$TMP_LOG"; then
  echo "✅ クエリ成功: Prometheusが応答しています。"
else
  echo "❌ クエリ失敗: Prometheusからの応答がありません。"
fi

# remote_read のログ確認
echo
echo "=== Prometheusログ中の remote_read 関連メッセージ ==="
if [ -f "$PROM_LOG" ]; then
  grep -E "remote_read|remote storage|error|failed" "$PROM_LOG" | tail -n 20 || echo "ログに remote_read 関連メッセージはありません。"
else
  echo "⚠️ ログファイルが見つかりません: $PROM_LOG"
fi

# 設定ファイル確認
echo
echo "=== 追加チェック ==="
if [ -f "$PROM_CONFIG" ]; then
  echo "remote_read 設定が prometheus.yml に存在するか確認:"
  grep -A2 "remote_read" "$PROM_CONFIG" || echo "remote_read 設定が見つかりません。"
else
  echo "⚠️ 設定ファイルが見つかりません: $PROM_CONFIG"
fi

echo "---------------------------------------"
echo "完了しました。"
