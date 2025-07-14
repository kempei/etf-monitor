#!/bin/bash

# Lambda関数のビルドスクリプト

echo "Lambda関数のビルドを開始..."

# 作業ディレクトリの作成
WORK_DIR="lambda-build"
rm -rf $WORK_DIR
mkdir -p $WORK_DIR

# 必要なファイルをコピー
cp lambda/lambda_function.py $WORK_DIR/
cp lambda/requirements.txt $WORK_DIR/

# Dockerを使用してPython 3.11環境で依存関係をインストール
echo "Dockerを使用してPython 3.11環境で依存関係をインストール中..."
docker run --rm \
  -v "$PWD/$WORK_DIR":/var/task \
  public.ecr.aws/lambda/python:3.11 \
  /bin/sh -c "pip install -r requirements.txt -t . --upgrade && find . -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true && find . -type d -name '*.dist-info' -exec rm -rf {} + 2>/dev/null || true && find . -type d -name 'tests' -exec rm -rf {} + 2>/dev/null || true"

# Lambda関数用のディレクトリに戻す
rm -rf lambda/*
cp -r $WORK_DIR/* lambda/
rm -rf $WORK_DIR

echo "Lambda関数のビルドが完了しました！"