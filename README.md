# ETF定期買付監視システム

ETFの定期買付時の予算監視を自動化するPythonアプリケーションです。Twelve Data APIから最新の株価と為替レートを取得し、必要予算を計算してメール通知します。

AWS Lambda + EventBridgeによる自動実行に対応し、毎週金曜日の朝10時（JST）に自動でレポートを送信します。

## 機能

- 🌐 Twelve Data APIから自動で最新のETF価格を取得
- 💱 USD/JPY為替レートの自動取得
- 📊 月間・年間の必要予算計算
- 🎯 ボーナス月の追加購入対応
- 📧 AWS SESによるメール通知
- ⚠️ 予算超過時のアラート機能
- 🔐 AWS SSMパラメータストアによる設定管理

## 必要要件

- Python 3.8以上
- AWS アカウント（SES、SSM使用）
- AWS CLIの設定済み環境
- Twelve Data API キー（無料プランで可）

## インストール

```bash
# pipenvを使用する場合
pipenv install

# pipを使用する場合
pip install requests boto3
```

## AWS設定

### 1. AWS SES設定
- AWS SESでメール送信元アドレスを検証
- 本番環境の場合はサンドボックス解除が必要

### 2. SSMパラメータストア設定

#### Twelve Data APIキー
パラメータ `/twelve_data_api_key` を作成し、Twelve Data APIキーを設定：
- [Twelve Data](https://twelvedata.com/)から無料APIキーを取得
- AWS SSMに暗号化パラメータとして保存

```bash
aws ssm put-parameter \
  --name "/twelve_data_api_key" \
  --value "<APIキー>" \
  --type "SecureString" \
  --region ap-northeast-1
```

#### アプリケーション設定
以下の形式でパラメータ `/app/etfmonitor` を作成：

```json
{
  "sender": "送信元メールアドレス",
  "recipient": "受信先メールアドレス",
  "budget": 150000,
  "config": {
    "regular": {
      "VTI": {"symbol": "VTI", "shares": 1},
      "VEA": {"symbol": "VEA", "shares": 1},
      "VWO": {"symbol": "VWO", "shares": 1},
      "AGG": {"symbol": "AGG", "shares": 1}
    },
    "fixed": {
      "GLD": 10000,
      "IYR": 10000
    },
    "bonus": {
      "VTI": {"symbol": "VTI", "shares": 1},
      "VEA": {"symbol": "VEA", "shares": 1}
    }
  }
}
```

### 3. IAMポリシー
実行ユーザーに以下の権限が必要：
- `ses:SendEmail`
- `ssm:GetParameter` (対象: `/app/etfmonitor`, `/twelve_data_api_key`)

## 使用方法

### ローカル実行
```bash
# 直接実行（シンボリックリンク経由）
python etf-monitor.py

# またはLambda関数を直接実行
python cdk/lambda/lambda_function.py

# スクリプトとして実行（実行権限が必要）
chmod +x cdk/lambda/lambda_function.py
./cdk/lambda/lambda_function.py
```

### AWS Lambda デプロイ（推奨）

#### CDKを使用したデプロイ
```bash
# CDKディレクトリに移動
cd cdk

# 依存関係をインストール
npm install

# 初回のみ：CDK Bootstrap
npx cdk bootstrap

# デプロイ実行
npm run deploy

# または付属のスクリプトを使用
./deploy.sh
```

#### デプロイ内容
- **Lambda関数**: Python 3.11、10分タイムアウト、512MBメモリ
- **EventBridge**: 毎週金曜日 10:00 JST (01:00 UTC) に自動実行
- **IAM権限**: SSMパラメータ読み取り（`/app/etfmonitor`, `/twelve_data_api_key`）、SESメール送信

#### 手動でのLambdaテスト実行
```bash
# Lambda関数名を取得
aws cloudformation describe-stacks \
  --stack-name EtfMonitorStack \
  --region ap-northeast-1 \
  --query 'Stacks[0].Outputs[?OutputKey==`FunctionName`].OutputValue' \
  --output text

# テスト実行
aws lambda invoke \
  --function-name <上記で取得した関数名> \
  --region ap-northeast-1 \
  output.json
```

## 定期実行設定

### AWS Lambda + EventBridge（デプロイ済み）
CDKデプロイにより、以下の設定が自動的に行われます：
- 毎週金曜日の朝10時（JST）に自動実行
- CloudWatch Logsに実行ログを記録

### Cron設定例（ローカル実行の場合）
```bash
# 毎週金曜日朝10時に実行
0 10 * * 5 cd /path/to/etf-monitor && /usr/bin/python3 cdk/lambda/lambda_function.py
```

## 設定項目説明

### budget
月間予算額（円）

### config.regular
毎月購入するETFの設定
- symbol: Twelve Dataのティッカーシンボル
- shares: 購入株数

### config.fixed
固定額で積み立てる項目
- キー: 項目名
- 値: 固定金額（円）

### config.bonus
ボーナス月（6月・12月）に追加購入するETFの設定

## アラート条件

- 月間予算との差額が20,000円以下になるとアラートメールを送信
- 予算超過時は「危険」レベルのアラート
- 差額10,000円以下は「注意」レベル

## トラブルシューティング

### Twelve Data API接続エラー
- ネットワーク接続を確認
- APIキーが正しく設定されているか確認（SSMパラメータ `/twelve_data_api_key`）
- APIレート制限（無料プラン: 8リクエスト/分）に注意
- 実行時間が長い場合は正常（レート制限のため8秒間隔で取得）

### AWS SESエラー
- メールアドレスの検証状態を確認
- IAM権限を確認
- リージョン設定を確認（デフォルト: ap-northeast-1）

### SSMパラメータエラー
- パラメータ名が正しいか確認
- JSON形式が正しいか確認
- IAM権限を確認

### Lambda実行エラー
- CloudWatch Logsで詳細なエラーログを確認
```bash
# 最新のログストリームを確認
aws logs describe-log-streams \
  --log-group-name /aws/lambda/<Lambda関数名> \
  --order-by LastEventTime \
  --descending \
  --limit 1
```

### CDKデプロイエラー
- AWS認証情報が正しく設定されているか確認
- CDK Bootstrapが完了しているか確認
- Dockerがインストールされていない場合は、`cdk/build-lambda.sh`を実行してから再デプロイ

## ライセンス

このプロジェクトはプライベート使用を想定しています。