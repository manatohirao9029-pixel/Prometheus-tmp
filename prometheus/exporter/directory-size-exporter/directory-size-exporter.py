#!/usr/bin/env python3
"""
Prometheus exporter for directory disk usage
各ディレクトリの使用容量を取得し、Prometheus形式でエクスポートします
"""

import os
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from prometheus_client import Counter, Gauge, generate_latest, CONTENT_TYPE_LATEST

# Prometheusメトリクスの定義
directory_size_bytes = Gauge(
    'directory_size_bytes',
    'Directory size in bytes',
    ['directory', 'path']
)

directory_size_mb = Gauge(
    'directory_size_mb',
    'Directory size in megabytes',
    ['directory', 'path']
)

scrape_errors = Counter(
    'directory_exporter_scrape_errors_total',
    'Total number of scrape errors'
)

# 監視するディレクトリのリスト（環境変数から取得、デフォルトは主要なディレクトリ）
DEFAULT_DIRECTORIES = [
    '/',
    '/home',
    '/var',
    '/usr',
    '/opt',
    '/tmp',
    '/root',
]


def get_directory_size(directory):
    """
    指定されたディレクトリの使用容量を取得します
    duコマンドを使用してバイト単位で取得
    """
    try:
        # duコマンドでディレクトリのサイズを取得（バイト単位）
        result = subprocess.run(
            ['du', '-sb', directory],
            capture_output=True,
            text=True,
            timeout=300,  # 5分のタイムアウト
            check=True
        )
        
        # 出力例: "12345678\t/path/to/directory"
        size_bytes = int(result.stdout.split()[0])
        return size_bytes
    except subprocess.TimeoutExpired:
        print(f"Warning: Timeout while getting size for {directory}")
        scrape_errors.inc()
        return None
    except subprocess.CalledProcessError as e:
        print(f"Error getting size for {directory}: {e}")
        scrape_errors.inc()
        return None
    except Exception as e:
        print(f"Unexpected error for {directory}: {e}")
        scrape_errors.inc()
        return None


def get_subdirectories(directory, max_depth=1, current_depth=0):
    """
    指定されたディレクトリのサブディレクトリを取得します（再帰的）
    max_depth: 監視する階層の深さ（1=直下のみ、2=2階層下まで、など）
    """
    subdirs = []
    
    # 最大深度に達した場合は終了
    if current_depth >= max_depth:
        return subdirs
    
    try:
        if not os.path.isdir(directory):
            return subdirs
        
        for item in os.listdir(directory):
            item_path = os.path.join(directory, item)
            if os.path.isdir(item_path) and not os.path.islink(item_path):
                subdirs.append(item_path)
                # 再帰的にサブディレクトリを取得
                if current_depth < max_depth - 1:
                    subdirs.extend(get_subdirectories(item_path, max_depth, current_depth + 1))
    except PermissionError:
        print(f"Permission denied: {directory}")
    except Exception as e:
        print(f"Error listing {directory}: {e}")
    
    return subdirs


def collect_metrics():
    """
    メトリクスを収集します
    """
    # 環境変数から監視対象ディレクトリを取得
    directories_env = os.environ.get('DIRECTORIES', '')
    if directories_env:
        directories = [d.strip() for d in directories_env.split(',') if d.strip()]
    else:
        directories = DEFAULT_DIRECTORIES
    
    # 各ディレクトリのサイズを取得
    for directory in directories:
        if not os.path.exists(directory):
            print(f"Warning: Directory does not exist: {directory}")
            continue
        
        # ディレクトリ名を取得（ラベル用）
        dir_name = os.path.basename(directory) or 'root'
        
        # ディレクトリのサイズを取得
        size_bytes = get_directory_size(directory)
        
        if size_bytes is not None:
            # メトリクスを設定
            directory_size_bytes.labels(
                directory=dir_name,
                path=directory
            ).set(size_bytes)
            
            # MB単位でも設定
            size_mb = size_bytes / (1024 * 1024)
            directory_size_mb.labels(
                directory=dir_name,
                path=directory
            ).set(size_mb)
            
            print(f"Collected: {directory} = {size_bytes} bytes ({size_mb:.2f} MB)")
        
        # サブディレクトリも監視する場合（オプション）
        if os.environ.get('INCLUDE_SUBDIRECTORIES', 'false').lower() == 'true':
            # 監視する階層の深さを取得（デフォルト: 2階層下まで）
            max_depth = int(os.environ.get('MAX_DEPTH', '2'))
            subdirs = get_subdirectories(directory, max_depth=max_depth)
            for subdir in subdirs:
                subdir_name = os.path.basename(subdir) or 'root'
                subdir_size = get_directory_size(subdir)
                
                if subdir_size is not None:
                    directory_size_bytes.labels(
                        directory=subdir_name,
                        path=subdir
                    ).set(subdir_size)
                    
                    size_mb = subdir_size / (1024 * 1024)
                    directory_size_mb.labels(
                        directory=subdir_name,
                        path=subdir
                    ).set(size_mb)


class ExporterHandler(BaseHTTPRequestHandler):
    """
    HTTPリクエストハンドラー
    """
    def do_GET(self):
        if self.path == '/metrics':
            # メトリクスを収集
            collect_metrics()
            
            # Prometheus形式でメトリクスを返す
            self.send_response(200)
            self.send_header('Content-Type', CONTENT_TYPE_LATEST)
            self.end_headers()
            self.wfile.write(generate_latest())
        elif self.path == '/':
            # ヘルスチェック用
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            self.wfile.write(b'''
            <html>
            <head><title>Directory Exporter</title></head>
            <body>
            <h1>Directory Exporter</h1>
            <p><a href="/metrics">Metrics</a></p>
            </body>
            </html>
            ''')
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        # ログを抑制（必要に応じて有効化）
        pass


def main():
    """
    メイン関数
    """
    port = int(os.environ.get('EXPORTER_PORT', '9101'))
    host = os.environ.get('EXPORTER_HOST', '0.0.0.0')
    
    print(f"Starting Directory Exporter on {host}:{port}")
    print(f"Monitoring directories: {os.environ.get('DIRECTORIES', 'default')}")
    
    server = HTTPServer((host, port), ExporterHandler)
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


if __name__ == '__main__':
    main()

