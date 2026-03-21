import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as path from 'path';

export class EtfMonitorStackSimple extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    console.log('Creating Lambda function without layer...');

    // Lambda関数の作成（レイヤーなし）
    const etfMonitorFunction = new lambda.Function(this, 'EtfMonitorFunction', {
      runtime: lambda.Runtime.PYTHON_3_11,
      code: lambda.Code.fromAsset(path.join(__dirname, '../lambda')),
      handler: 'lambda_function.lambda_handler',
      timeout: cdk.Duration.minutes(10),
      memorySize: 512,
      environment: {
        PARAMETER_NAME: '/app/etfmonitor'
      },
      description: 'ETF定期買付予算監視Lambda関数（シンプル版）',
    });

    console.log('Lambda function created successfully');
  }
}