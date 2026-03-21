import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as events from 'aws-cdk-lib/aws-events';
import * as targets from 'aws-cdk-lib/aws-events-targets';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as path from 'path';

export class EtfMonitorStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // Lambda関数の作成（requestsライブラリは関数パッケージに含まれる）
    const etfMonitorFunction = new lambda.Function(this, 'EtfMonitorFunction', {
      runtime: lambda.Runtime.PYTHON_3_11,
      code: lambda.Code.fromAsset(path.join(__dirname, '../lambda/function.zip')),
      handler: 'lambda_function.lambda_handler',
      timeout: cdk.Duration.minutes(10),
      memorySize: 512,
      environment: {
        PARAMETER_NAME: '/app/etfmonitor'
      },
      description: 'ETF定期買付予算監視Lambda関数',
    });

    // Lambda関数にSSMパラメータストアとSESへのアクセス権限を付与
    etfMonitorFunction.addToRolePolicy(new iam.PolicyStatement({
      actions: ['ssm:GetParameter'],
      resources: [
        `arn:aws:ssm:ap-northeast-1:${this.account}:parameter/app/etfmonitor`,
        `arn:aws:ssm:ap-northeast-1:${this.account}:parameter/twelve_data_api_key`
      ],
    }));

    etfMonitorFunction.addToRolePolicy(new iam.PolicyStatement({
      actions: ['ses:SendEmail'],
      resources: ['*'],
    }));

    // EventBridgeルールの作成（毎週金曜日の朝10時JST = 01:00 UTC）
    const rule = new events.Rule(this, 'EtfMonitorScheduleRule', {
      schedule: events.Schedule.expression('cron(0 1 ? * FRI *)'), // 毎週金曜日 01:00 UTC (10:00 JST)
      description: 'ETF定期買付予算監視を毎週金曜日の朝10時(JST)に実行',
    });

    // EventBridgeルールにLambda関数をターゲットとして追加
    rule.addTarget(new targets.LambdaFunction(etfMonitorFunction));

    // 出力
    new cdk.CfnOutput(this, 'FunctionName', {
      value: etfMonitorFunction.functionName,
      description: 'Lambda関数名',
    });

    new cdk.CfnOutput(this, 'FunctionArn', {
      value: etfMonitorFunction.functionArn,
      description: 'Lambda関数ARN',
    });

    new cdk.CfnOutput(this, 'ScheduleRule', {
      value: rule.ruleName,
      description: 'EventBridgeルール名',
    });
  }
}