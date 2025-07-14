# ETF Monitor CDK Stack

AWS CDKを使用してETF監視システムをLambdaにデプロイするためのコードです。

## 構成

- **Lambda関数**: ETF価格監視と予算アラート送信
- **EventBridge**: 毎週金曜日の朝10時(JST)に自動実行
- **IAM Role**: SSMパラメータストアとSESへのアクセス権限

## 前提条件

1. AWS CLIがインストールされ、認証情報が設定されていること
2. Node.js 18以上がインストールされていること
3. AWS SSMパラメータストア `/app/etfmonitor` が設定されていること
4. AWS SESで送信元メールアドレスが検証済みであること

## デプロイ方法

### 1. 依存関係のインストール

```bash
cd cdk
npm install
```

### 2. TypeScriptのビルド

```bash
npm run build
```

### 3. CDK Bootstrap（初回のみ）

```bash
npx cdk bootstrap
```

### 4. デプロイ

```bash
npm run deploy
```

または、付属のデプロイスクリプトを使用：

```bash
./deploy.sh
```

## 設定

Lambda関数は以下の環境変数を使用します：

- `PARAMETER_NAME`: `/app/etfmonitor` (SSMパラメータ名)
- `AWS_REGION`: `ap-northeast-1` (東京リージョン)

## スケジュール

EventBridgeルールにより、以下のスケジュールで実行されます：

- **実行時刻**: 毎週金曜日 10:00 JST (01:00 UTC)
- **Cron式**: `cron(0 1 ? * FRI *)`

## 管理コマンド

```bash
# スタックの状態確認
npx cdk list

# 変更内容の確認
npx cdk diff

# スタックの削除
npm run destroy
```

## トラブルシューティング

### Lambda関数が実行されない場合

1. CloudWatch Logsでエラーを確認
2. Lambda関数のIAMロールに必要な権限があるか確認
3. SSMパラメータが正しく設定されているか確認

### メールが送信されない場合

1. SESのサンドボックス制限を確認
2. 送信元・送信先メールアドレスが検証済みか確認
3. Lambda関数のSES権限を確認

## アーキテクチャ

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│ EventBridge │────▶│    Lambda    │────▶│     SES     │
│  (Weekly)   │     │   Function   │     │   (Email)   │
└─────────────┘     └──────────────┘     └─────────────┘
                            │
                            ▼
                    ┌──────────────┐
                    │     SSM      │
                    │ Parameter    │
                    │    Store     │
                    └──────────────┘
```