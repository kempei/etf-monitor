# ETF Monitor - Claude AI コンテキスト

このドキュメントは、Claude AIがこのプロジェクトを理解し、効果的にサポートするための情報を提供します。

## プロジェクト概要

ETF（上場投資信託）の定期買付における予算管理を自動化するPythonアプリケーションです。

### ファイル構成
- `cdk/lambda/lambda_function.py`: メインのアプリケーションコード（Lambda関数）
- `etf-monitor.py`: 上記へのシンボリックリンク（ローカル実行用）
- `cdk/`: AWS CDKによるデプロイ構成

### 主要機能
1. **価格情報取得**: Yahoo Finance APIを使用してETF価格と為替レートを自動取得
2. **予算計算**: 月間・年間の必要予算を計算（ボーナス月対応）
3. **アラート通知**: AWS SESを使用したメール通知
4. **設定管理**: AWS SSMパラメータストアによる秘密情報管理

## アーキテクチャ

### 技術スタック
- **言語**: Python 3.8+
- **主要ライブラリ**: 
  - `yfinance`: Yahoo Finance API wrapper
  - `boto3`: AWS SDK for Python
- **AWS サービス**:
  - SES (Simple Email Service): メール送信
  - SSM Parameter Store: 設定値の安全な保存

### クラス構造
- `ETFMonitor`: メインクラス
  - 価格取得、計算、通知の全機能を統合
  - AWS接続の管理

## 重要な実装詳細

### 価格取得の仕組み
```python
# Yahoo FinanceからETF価格を取得
ticker = yf.Ticker(symbol)
data = ticker.history(period="1d")
price = data['Close'].iloc[-1]
```

### Lambda Handler
Lambda実行時のエントリーポイント：
```python
def lambda_handler(event, context):
    try:
        monitor = ETFMonitor()
        monitor.run()
        return {
            'statusCode': 200,
            'body': json.dumps({'message': 'ETF monitoring completed successfully'})
        }
    except Exception as e:
        print(f"エラー: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }
```

### 設定構造（SSMパラメータ）
```json
{
  "sender": "送信元メール",
  "recipient": "受信先メール",
  "budget": 月間予算（円）,
  "config": {
    "regular": { /* 毎月購入 */ },
    "fixed": { /* 固定額積立 */ },
    "bonus": { /* ボーナス月追加 */ }
  }
}
```

### エラーハンドリング
- Yahoo Finance接続エラー時はデフォルト値を使用
- AWS接続エラーは例外として伝播

## 開発ガイドライン

### コード修正時の注意点

1. **価格取得の信頼性**
   - Yahoo Finance APIは時々不安定
   - 必ずtry-exceptでエラーハンドリング
   - デフォルト値を設定

2. **AWS権限**
   - SES送信権限が必要
   - SSMパラメータ読み取り権限が必要
   - リージョンは`ap-northeast-1`（東京）

3. **計算精度**
   - 為替計算は整数に丸める（円単位）
   - 株数は設定値を厳密に使用

### よくある変更要求

1. **新しいETFの追加**
   - SSMパラメータのconfig.regularまたはconfig.bonusに追加
   - シンボルがYahoo Financeで有効か確認

2. **アラート条件の変更**
   - `should_alert`の条件を変更（現在: 差額2万円以下）
   - HTMLレポートのアラートレベル判定も調整

3. **レポート形式の変更**
   - `create_report_html`メソッドを修正
   - CSSスタイルはインラインで記述

## テスト方法

### ローカルテスト
```bash
# AWS認証情報を設定
export AWS_PROFILE=your-profile

# 実行
python etf-monitor.py
```

### デバッグのポイント
- 各メソッドは独立してテスト可能
- 価格取得は個別にテスト推奨
- メール送信は最後に確認

## デプロイ構成

### AWS CDK構成
プロジェクトには`cdk/`ディレクトリがあり、AWS CDKを使用したデプロイが可能です。

#### ディレクトリ構造
```
cdk/
├── bin/              # CDKエントリーポイント
├── lib/              # CDKスタック定義
├── lambda/           # Lambda関数コード
├── deploy.sh         # デプロイスクリプト
└── build-lambda.sh   # Lambda依存関係ビルドスクリプト
```

#### デプロイされるリソース
- **Lambda関数**: ETF監視ロジックを実行
- **EventBridge Rule**: 毎週金曜日10:00 JSTに実行
- **IAM Role**: 必要な権限を持つ実行ロール
- **CloudWatch Logs**: 実行ログの保存

### デプロイ手順
1. `cd cdk`
2. `npm install`
3. `npx cdk bootstrap` (初回のみ)
4. `./build-lambda.sh` (requestsライブラリを含むパッケージをビルド)
5. `npm run deploy`

### Lambda関数の更新
メインロジックを更新する場合：
1. `cdk/lambda/lambda_function.py`を直接編集
2. `lambda_handler`関数が存在することを確認
3. 依存関係を更新した場合は`cdk/lambda/requirements.txt`を編集
4. `./build-lambda.sh`でパッケージをビルド
5. CDKで再デプロイ (`cd cdk && npm run deploy`)

※ `etf-monitor.py`はシンボリックリンクなので、どちらを編集しても同じです。

## API切り替え履歴

### 2025年7月: yfinanceからAlpha Vantageへ移行
- **理由**: Yahoo FinanceからHTTP 429エラー（Too Many Requests）が発生
- **変更内容**:
  - yfinance依存を削除し、requestsライブラリを使用
  - Alpha Vantage APIキーをSSMパラメータから取得
  - APIレート制限対策（12秒間隔の待機）
  - Lambdaタイムアウトを5分から10分に延長
  - **Lambdaレイヤーを削除**: pandas、numpy、yfinanceが不要になったため、44MBのレイヤーから1MBのパッケージに削減
  - エラー時のデフォルト値使用を廃止し、エラーレポートメール送信機能を追加

## 今後の拡張案

1. **データベース連携**
   - 価格履歴の保存
   - トレンド分析機能

2. **通知方法の多様化**
   - Slack連携
   - LINE通知

3. **投資戦略の高度化**
   - リバランス提案
   - 為替ヘッジ計算

4. **監視機能の強化**
   - Lambda実行失敗時の通知
   - 価格取得エラーの詳細レポート

## 注意事項

- 本番環境ではAWS SESのサンドボックス解除が必要
- 為替レートは市場時間外は前日終値
- Yahoo Finance APIの利用規約を遵守

## リソース

- [yfinance Documentation](https://pypi.org/project/yfinance/)
- [AWS SDK for Python (Boto3)](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)
- [AWS SES Documentation](https://docs.aws.amazon.com/ses/)
- [AWS Systems Manager Parameter Store](https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-parameter-store.html)