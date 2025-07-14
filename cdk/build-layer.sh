#!/bin/bash

# Lambda Layer用の依存関係ビルドスクリプト

echo "Lambda Layer用の依存関係をビルド中..."

cd "$(dirname "$0")"

# pythonディレクトリを作成
rm -rf lambda-layer/python
mkdir -p lambda-layer/python

# pip installを実行（プラットフォーム指定）
pip install \
  --platform manylinux2014_x86_64 \
  --target=lambda-layer/python \
  --implementation cp \
  --python-version 3.11 \
  --only-binary=:all: \
  --upgrade \
  -r lambda-layer/requirements.txt

# 不要なファイルを削除
find lambda-layer/python -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find lambda-layer/python -type d -name "*.dist-info" -exec rm -rf {} + 2>/dev/null || true
find lambda-layer/python -type d -name "tests" -exec rm -rf {} + 2>/dev/null || true
find lambda-layer/python -type d -name "test" -exec rm -rf {} + 2>/dev/null || true

echo "Lambda Layer用の依存関係のビルドが完了しました！"