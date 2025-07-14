#!/usr/bin/env python3
"""
ETF定期買付予算監視システム
- Alpha Vantage APIから自動で株価取得
- 為替レートも自動取得
- AWS SESでメール通知
- ボーナス月を含めた月平均計算
"""

import boto3
import requests
from datetime import datetime
import json
from typing import Dict, Tuple
import os
import time

# AWS設定
AWS_REGION = 'ap-northeast-1'  # 東京リージョン
PARAMETER_NAME = '/app/etfmonitor'  # SSMパラメータ名
API_KEY_PARAMETER = '/alpha_vantage_api_key'  # Alpha Vantage APIキーのパラメータ名

class ETFMonitor:
    def __init__(self):
        self.ses_client = boto3.client('ses', region_name=AWS_REGION)
        self.ssm_client = boto3.client('ssm', region_name=AWS_REGION)
        self.prices = {}
        self.usd_jpy = 0
        self.config = self._load_config_from_ssm()
        self.api_key = self._load_api_key()
        
    def _load_config_from_ssm(self) -> Dict:
        """SSMパラメータストアから設定を読み込む"""
        try:
            response = self.ssm_client.get_parameter(
                Name=PARAMETER_NAME,
                WithDecryption=True
            )
            return json.loads(response['Parameter']['Value'])
        except self.ssm_client.exceptions.ParameterNotFound:
            print(f"エラー: パラメータ {PARAMETER_NAME} が見つかりません")
            raise
        except json.JSONDecodeError as e:
            print(f"エラー: パラメータの JSON パースに失敗: {e}")
            raise
        except Exception as e:
            print(f"エラー: パラメータの取得に失敗: {e}")
            raise
    
    def _load_api_key(self) -> str:
        """Alpha Vantage APIキーをSSMから読み込む"""
        try:
            response = self.ssm_client.get_parameter(
                Name=API_KEY_PARAMETER,
                WithDecryption=True
            )
            return response['Parameter']['Value']
        except Exception as e:
            print(f"エラー: APIキーの取得に失敗: {e}")
            raise
        
    def get_usd_jpy_rate(self) -> float:
        """USD/JPY為替レートを取得"""
        try:
            print("USD/JPY為替レート取得開始...")
            # Alpha VantageのFX_DAILY APIを使用
            url = f"https://www.alphavantage.co/query?function=FX_DAILY&from_symbol=USD&to_symbol=JPY&apikey={self.api_key}"
            
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            print(f"Alpha Vantage FX response keys: {list(data.keys())}")
            
            if 'Error Message' in data:
                raise Exception(f"Alpha Vantage API error: {data['Error Message']}")
            
            if 'Time Series FX (Daily)' in data:
                time_series = data['Time Series FX (Daily)']
                # 最新の日付のデータを取得
                latest_date = sorted(time_series.keys(), reverse=True)[0]
                latest_data = time_series[latest_date]
                close_price = float(latest_data['4. close'])
                self.usd_jpy = close_price
                print(f"USD/JPY rate from Alpha Vantage: {self.usd_jpy} (Date: {latest_date})")
            else:
                raise Exception("為替データが見つかりません")
                
            return self.usd_jpy
            
        except Exception as e:
            print(f"為替レート取得エラー: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            raise
    
    def get_etf_prices(self) -> Dict[str, float]:
        """ETF価格を取得"""
        all_symbols = set()
        
        print("ETF価格取得開始...")
        # 必要な全シンボルを収集
        for etf_data in self.config['config']['regular'].values():
            all_symbols.add(etf_data['symbol'])
        for etf_data in self.config['config']['bonus'].values():
            if 'symbol' in etf_data:
                all_symbols.add(etf_data['symbol'])
        
        print(f"取得対象シンボル: {all_symbols}")
        
        # 価格取得（Alpha Vantageは1分あたり5リクエストの制限があるため遅延を入れる）
        for i, symbol in enumerate(all_symbols):
            try:
                print(f"\n{symbol}の価格取得中...")
                
                # Alpha VantageのGLOBAL_QUOTE APIを使用
                url = f"https://www.alphavantage.co/query?function=GLOBAL_QUOTE&symbol={symbol}&apikey={self.api_key}"
                
                response = requests.get(url, timeout=30)
                response.raise_for_status()
                
                data = response.json()
                print(f"{symbol} Alpha Vantage response keys: {list(data.keys())}")
                
                if 'Error Message' in data:
                    raise Exception(f"{symbol} API error: {data['Error Message']}")
                elif 'Global Quote' in data and data['Global Quote']:
                    quote = data['Global Quote']
                    if '05. price' in quote:
                        price = float(quote['05. price'])
                        self.prices[symbol] = price
                        print(f"{symbol} price: ${price}")
                    else:
                        raise Exception(f"{symbol}の価格データが見つかりません")
                else:
                    raise Exception(f"{symbol}のデータが見つかりません")
                
                # レート制限対策（5リクエスト/分なので12秒待機）
                if i < len(all_symbols) - 1:  # 最後のシンボル以外は待機
                    print("レート制限対策のため待機中...")
                    time.sleep(12)
                    
            except Exception as e:
                print(f"{symbol}価格取得エラー: {type(e).__name__}: {e}")
                import traceback
                traceback.print_exc()
                raise
        
        print(f"\n取得した価格: {self.prices}")
        return self.prices
    
    def calculate_monthly_cost(self) -> Tuple[int, Dict]:
        """月間必要額を計算"""
        details = {}
        total = 0
        
        # 株数指定のETF
        for etf, config in self.config['config']['regular'].items():
            price_usd = self.prices.get(config['symbol'], 100)
            price_jpy = int(price_usd * self.usd_jpy * config['shares'])
            details[etf] = {
                'shares': config['shares'],
                'price_usd': price_usd,
                'price_jpy': price_jpy
            }
            total += price_jpy
        
        # 固定額積立
        for etf, amount in self.config['config']['fixed'].items():
            details[etf] = {'fixed_amount': amount}
            total += amount
        
        return total, details
    
    def calculate_bonus_cost(self) -> Tuple[int, Dict]:
        """ボーナス月の追加必要額を計算"""
        details = {}
        total = 0
        
        for etf, config in self.config['config']['bonus'].items():
            if 'symbol' in config:
                price_usd = self.prices.get(config['symbol'], 100)
                price_jpy = int(price_usd * self.usd_jpy * config['shares'])
                details[etf] = {
                    'shares': config['shares'],
                    'price_usd': price_usd,
                    'price_jpy': price_jpy
                }
                total += price_jpy
        
        return total, details
    
    def calculate_yearly_average(self, monthly_cost: int, bonus_cost: int) -> Tuple[int, int]:
        """年間平均を計算（ボーナス月含む）"""
        # 通常月10ヶ月 + ボーナス月2ヶ月
        yearly_total = (monthly_cost * 12) + (bonus_cost * 2)
        monthly_average = yearly_total // 12
        return yearly_total, monthly_average
    
    def send_alert_email(self, subject: str, body: str):
        """AWS SESでメール送信"""
        try:
            response = self.ses_client.send_email(
                Source=self.config['sender'],
                Destination={'ToAddresses': [self.config['recipient']]},
                Message={
                    'Subject': {'Data': subject},
                    'Body': {'Html': {'Data': body}}
                }
            )
            print(f"メール送信成功: {response['MessageId']}")
        except Exception as e:
            print(f"メール送信エラー: {e}")
    
    def create_report_html(self, monthly_cost: int, monthly_details: Dict, 
                          bonus_cost: int, bonus_details: Dict,
                          yearly_total: int, monthly_average: int) -> str:
        """レポートHTMLを作成"""
        monthly_budget = self.config['budget']
        yearly_budget = monthly_budget * 12  # 年間予算を月間予算から計算
        margin = monthly_budget - monthly_cost
        yearly_margin = yearly_budget - yearly_total
        monthly_avg_margin = (yearly_budget // 12) - monthly_average
        
        # アラートレベル判定
        if margin < 0:
            alert_level = "danger"
            alert_color = "#f44336"
            alert_text = "危険：予算超過"
        elif margin < 10000:
            alert_level = "warning"
            alert_color = "#ff9800"
            alert_text = "注意：余裕が少ない"
        else:
            alert_level = "ok"
            alert_color = "#4CAF50"
            alert_text = "安全：予算内"
        
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 20px; }}
                .container {{ max-width: 600px; margin: 0 auto; }}
                .alert {{ padding: 15px; border-radius: 5px; margin: 20px 0; }}
                .alert-{alert_level} {{ background-color: {alert_color}; color: white; }}
                table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
                th, td {{ padding: 10px; text-align: left; border-bottom: 1px solid #ddd; }}
                th {{ background-color: #f5f5f5; }}
                .total {{ font-weight: bold; font-size: 1.2em; }}
                .section {{ margin: 30px 0; }}
                .status {{ font-size: 0.9em; color: #666; }}
            </style>
        </head>
        <body>
            <div class="container">
                <h1>ETF定期買付 予算監視レポート</h1>
                <p>レポート生成日時: {datetime.now().strftime('%Y年%m月%d日 %H:%M')}</p>
                <p>USD/JPY: {self.usd_jpy:.2f}円</p>
                
                <div class="alert alert-{alert_level}">
                    <h2>{alert_text}</h2>
                    <p>月間予算: {monthly_budget:,}円</p>
                    <p>必要額: {monthly_cost:,}円</p>
                    <p>差額: {margin:,}円</p>
                </div>
                
                <div class="section">
                    <h3>毎月の購入内容</h3>
                    <table>
                        <tr><th>銘柄</th><th>株数</th><th>単価(USD)</th><th>必要額(JPY)</th></tr>
        """
        
        # 通常購入分
        for etf, details in monthly_details.items():
            if 'shares' in details:
                html += f"""
                        <tr>
                            <td>{etf}</td>
                            <td>{details['shares']}株</td>
                            <td>${details['price_usd']:.2f}</td>
                            <td>{details['price_jpy']:,}円</td>
                        </tr>
                """
            else:
                html += f"""
                        <tr>
                            <td>{etf}</td>
                            <td>積立</td>
                            <td>-</td>
                            <td>{details['fixed_amount']:,}円</td>
                        </tr>
                """
        
        html += f"""
                        <tr class="total">
                            <td colspan="3">合計</td>
                            <td>{monthly_cost:,}円</td>
                        </tr>
                    </table>
                </div>
                
                <div class="section">
                    <h3>ボーナス月（6月・12月）の追加購入</h3>
                    <table>
                        <tr><th>銘柄</th><th>追加株数</th><th>単価(USD)</th><th>追加額(JPY)</th></tr>
        """
        
        # ボーナス購入分
        for etf, details in bonus_details.items():
            html += f"""
                        <tr>
                            <td>{etf}</td>
                            <td>{details['shares']}株</td>
                            <td>${details['price_usd']:.2f}</td>
                            <td>{details['price_jpy']:,}円</td>
                        </tr>
            """
        
        html += f"""
                        <tr class="total">
                            <td colspan="3">ボーナス月追加額</td>
                            <td>{bonus_cost:,}円</td>
                        </tr>
                    </table>
                </div>
                
                <div class="section">
                    <h3>年間サマリー（ボーナス月含む）</h3>
                    <table>
                        <tr><td>通常月（12ヶ月）</td><td>{monthly_cost * 12:,}円</td></tr>
                        <tr><td>ボーナス月追加（2回）</td><td>{bonus_cost * 2:,}円</td></tr>
                        <tr class="total"><td>年間合計</td><td>{yearly_total:,}円</td></tr>
                        <tr class="total"><td>月平均</td><td>{monthly_average:,}円</td></tr>
                    </table>
                    
                    <p><strong>年間予算との差額:</strong> {yearly_margin:,}円</p>
                    <p><strong>月平均予算(15万円)との差額:</strong> {monthly_avg_margin:,}円</p>
                </div>
                
                <div class="section">
                    <h3>各ETF現在価格</h3>
                    <ul>
        """
        
        for symbol, price in sorted(self.prices.items()):
            html += f"<li>{symbol}: ${price:.2f}</li>"
        
        html += """
                    </ul>
                </div>
            </div>
        </body>
        </html>
        """
        
        return html
    
    def create_error_report(self, error_message: str, error_type: str = "API取得エラー") -> str:
        """エラーレポートHTMLを作成"""
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 20px; }}
                .container {{ max-width: 600px; margin: 0 auto; }}
                .alert {{ padding: 15px; border-radius: 5px; margin: 20px 0; }}
                .alert-error {{ background-color: #f44336; color: white; }}
                .error-details {{ background-color: #f5f5f5; padding: 15px; border-radius: 5px; margin: 20px 0; }}
                .section {{ margin: 30px 0; }}
                h1 {{ color: #333; }}
                pre {{ white-space: pre-wrap; word-wrap: break-word; }}
            </style>
        </head>
        <body>
            <div class="container">
                <h1>ETF定期買付 エラーレポート</h1>
                <p>レポート生成日時: {datetime.now().strftime('%Y年%m月%d日 %H:%M')}</p>
                
                <div class="alert alert-error">
                    <h2>{error_type}</h2>
                    <p>ETF価格または為替レートの取得に失敗しました。</p>
                </div>
                
                <div class="section">
                    <h3>エラー詳細</h3>
                    <div class="error-details">
                        <pre>{error_message}</pre>
                    </div>
                </div>
                
                <div class="section">
                    <h3>影響</h3>
                    <ul>
                        <li>現在の予算計算ができません</li>
                        <li>定期買付の見直しが必要な場合があります</li>
                    </ul>
                </div>
                
                <div class="section">
                    <h3>推奨アクション</h3>
                    <ul>
                        <li>Alpha Vantage APIの状態を確認してください</li>
                        <li>APIキーの有効性を確認してください</li>
                        <li>APIレート制限に達していないか確認してください</li>
                        <li>必要に応じて手動で価格を確認してください</li>
                    </ul>
                </div>
                
                <div class="section">
                    <p><strong>このエラーが継続する場合は、システム管理者に連絡してください。</strong></p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return html
    
    def run(self):
        """メイン処理"""
        print("ETF監視システム開始...")
        
        try:
            # データ取得
            self.get_usd_jpy_rate()
            self.get_etf_prices()
            
            # 計算
            monthly_cost, monthly_details = self.calculate_monthly_cost()
            bonus_cost, bonus_details = self.calculate_bonus_cost()
            yearly_total, monthly_average = self.calculate_yearly_average(monthly_cost, bonus_cost)
            
            # 判定
            monthly_budget = self.config['budget']
            margin = monthly_budget - monthly_cost
            should_alert = margin < 20000  # 2万円以下でアラート
            
            # レポート作成
            html_body = self.create_report_html(
                monthly_cost, monthly_details,
                bonus_cost, bonus_details,
                yearly_total, monthly_average
            )
            
            # メール送信
            if should_alert:
                subject = f"【警告】ETF定期買付 予算アラート（差額: {margin:,}円）"
            else:
                subject = f"ETF定期買付 定期レポート（差額: {margin:,}円）"
            
            self.send_alert_email(subject, html_body)
            
            # コンソール出力
            print(f"為替レート: {self.usd_jpy:.2f}円")
            print(f"月間必要額: {monthly_cost:,}円")
            print(f"月間差額: {margin:,}円")
            print(f"月平均（ボーナス込）: {monthly_average:,}円")
            print(f"アラート送信: {'はい' if should_alert else 'いいえ'}")
            
        except Exception as e:
            # API取得エラー時の処理
            print(f"データ取得エラー: {type(e).__name__}: {e}")
            import traceback
            error_details = traceback.format_exc()
            
            # エラーレポート作成
            html_body = self.create_error_report(error_details)
            
            # エラーメール送信
            subject = "【エラー】ETF定期買付 データ取得失敗"
            self.send_alert_email(subject, html_body)
            
            # エラーを再度投げてLambdaのエラーとして記録
            raise

def lambda_handler(event, context):
    """Lambda エントリーポイント"""
    try:
        # 環境変数の設定
        print("Lambda環境情報:")
        print(f"Python version: {os.sys.version}")
        
        monitor = ETFMonitor()
        monitor.run()
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'ETF monitoring completed successfully'
            })
        }
    except Exception as e:
        print(f"エラー: {e}")
        import traceback
        traceback.print_exc()
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e)
            })
        }

if __name__ == "__main__":
    monitor = ETFMonitor()
    monitor.run()