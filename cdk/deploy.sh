#!/bin/bash

# ETF Monitor CDK Deployment Script

echo "ETF Monitor CDK デプロイメントスクリプト"
echo "======================================"

# 必要な環境変数の確認
if [ -z "$AWS_PROFILE" ] && [ -z "$AWS_ACCESS_KEY_ID" ]; then
    echo "エラー: AWS認証情報が設定されていません"
    echo "AWS_PROFILEまたはAWS_ACCESS_KEY_IDを設定してください"
    exit 1
fi

# TypeScriptのビルド
echo "1. TypeScriptをビルドしています..."
npm run build

# CDK Bootstrap (初回のみ必要)
echo "2. CDK Bootstrapを確認しています..."
npx cdk bootstrap aws://unknown-account/ap-northeast-1 2>/dev/null || echo "Bootstrap済み"

# スタックの合成（テスト）
echo "3. CDKスタックを合成しています..."
npm run synth

# デプロイ確認
echo ""
echo "4. デプロイを実行しますか？ (y/n)"
read -r response
if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
    echo "デプロイを開始します..."
    npm run deploy
    echo "デプロイが完了しました！"
else
    echo "デプロイをキャンセルしました"
    exit 0
fi