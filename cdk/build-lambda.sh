#!/bin/bash

# Lambda関数のビルドスクリプト
# requestsライブラリを含むデプロイパッケージを作成

echo "Lambda関数のビルドを開始..."

cd "$(dirname "$0")/lambda"

# 既存のビルド成果物を削除
rm -rf package function.zip

# パッケージディレクトリを作成
mkdir -p package

# 依存関係をインストール（Linux向け）
pipenv run pip install \
  --platform manylinux2014_x86_64 \
  --target=package \
  --implementation cp \
  --python-version 3.11 \
  --only-binary=:all: \
  --upgrade \
  -r requirements.txt

# Lambda関数をコピー
cp lambda_function.py package/

# ZIPファイルを作成
cd package
zip -r ../function.zip .
cd ..

# 一時ディレクトリを削除
rm -rf package

echo "Lambda関数のビルドが完了しました！"
echo "ファイルサイズ: $(ls -lh function.zip | awk '{print $5}')"