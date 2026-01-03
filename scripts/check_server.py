#!/usr/bin/env python3
"""
ASR Streaming Server 状态检查脚本

用于检查服务器健康状态、就绪状态和基本功能。
"""

import argparse
import json
import logging
import sys
import time
from typing import Dict, Any
import httpx

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ServerChecker:
    """服务器状态检查器"""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(timeout=10.0)

    def check_health(self) -> Dict[str, Any]:
        """检查健康状态"""
        try:
            response = self.client.get(f"{self.base_url}/health")
            response.raise_for_status()
            return {
                "status": "healthy",
                "status_code": response.status_code,
                "response": response.json() if response.content else {}
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e)
            }

    def check_ready(self) -> Dict[str, Any]:
        """检查就绪状态"""
        try:
            response = self.client.get(f"{self.base_url}/ready")
            response.raise_for_status()
            data = response.json() if response.content else {}
            return {
                "status": "ready" if response.status_code == 200 else "not_ready",
                "status_code": response.status_code,
                "response": data
            }
        except Exception as e:
            return {
                "status": "not_ready",
                "error": str(e)
            }

    def check_metrics(self) -> Dict[str, Any]:
        """检查指标端点"""
        try:
            response = self.client.get(f"{self.base_url}/metrics")
            if response.status_code == 200:
                return {
                    "status": "available",
                    "status_code": response.status_code,
                    "content_type": response.headers.get("content-type", "")
                }
            else:
                return {
                    "status": "unavailable",
                    "status_code": response.status_code
                }
        except Exception as e:
            return {
                "status": "unavailable",
                "error": str(e)
            }

    def check_server_info(self) -> Dict[str, Any]:
        """检查服务器信息"""
        try:
            # 尝试获取根路径（如果 FastAPI 自动文档可用）
            response = self.client.get(self.base_url)
            if response.status_code == 200:
                return {
                    "status": "available",
                    "status_code": response.status_code,
                    "content_type": response.headers.get("content-type", "")
                }
            else:
                return {
                    "status": "available",
                    "status_code": response.status_code
                }
        except Exception as e:
            return {
                "status": "unavailable",
                "error": str(e)
            }

    def run_checks(self, verbose: bool = False) -> Dict[str, Any]:
        """运行所有检查"""
        logger.info(f"检查服务器: {self.base_url}")

        checks = {
            "health": self.check_health(),
            "ready": self.check_ready(),
            "metrics": self.check_metrics(),
            "server_info": self.check_server_info()
        }

        # 汇总结果
        all_healthy = all(
            check["status"] in ["healthy", "ready", "available"]
            for check in checks.values()
            if "status" in check
        )

        summary = {
            "timestamp": time.time(),
            "base_url": self.base_url,
            "overall_status": "healthy" if all_healthy else "unhealthy",
            "checks": checks
        }

        # 打印结果
        self.print_results(summary, verbose)

        return summary

    def print_results(self, summary: Dict[str, Any], verbose: bool):
        """打印检查结果"""
        print("\n" + "=" * 60)
        print("ASR Streaming Server 状态检查")
        print("=" * 60)
        print(f"服务器: {summary['base_url']}")
        print(f"时间: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(summary['timestamp']))}")
        print(f"总体状态: {summary['overall_status'].upper()}")
        print("-" * 60)

        # 各个检查结果
        for check_name, check_result in summary["checks"].items():
            status = check_result.get("status", "unknown")
            status_display = "✅" if status in ["healthy", "ready", "available"] else "❌"

            print(f"{status_display} {check_name.upper():12} : {status}")

            if verbose and "status_code" in check_result:
                print(f"    状态码: {check_result['status_code']}")

            if verbose and "response" in check_result and check_result["response"]:
                print(f"    响应: {json.dumps(check_result['response'], indent=2, ensure_ascii=False)}")

            if verbose and "error" in check_result:
                print(f"    错误: {check_result['error']}")

        print("=" * 60)

        # 建议
        if summary["overall_status"] == "healthy":
            print("✅ 服务器运行正常，所有检查通过")
        else:
            print("❌ 服务器存在问题，请检查以下项目：")

            if summary["checks"]["health"]["status"] != "healthy":
                print("  - 健康检查失败，服务可能未运行或崩溃")

            if summary["checks"]["ready"]["status"] != "ready":
                print("  - 就绪检查失败，模型可能未加载完成")

            if summary["checks"]["metrics"]["status"] != "available":
                print("  - 指标端点不可用，监控功能可能有问题")

            if summary["checks"]["server_info"]["status"] != "available":
                print("  - 服务器信息不可用，服务可能未正确启动")

        print()

    def close(self):
        """关闭 HTTP 客户端"""
        self.client.close()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="ASR Streaming Server 状态检查")
    parser.add_argument(
        "--url",
        default="http://localhost:8000",
        help="服务器基础 URL"
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="显示详细输出"
    )
    parser.add_argument(
        "--retry",
        type=int,
        default=3,
        help="重试次数"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=2,
        help="重试间隔（秒）"
    )

    args = parser.parse_args()

    checker = ServerChecker(args.url)

    # 尝试重试
    for attempt in range(args.retry):
        if attempt > 0:
            logger.info(f"第 {attempt + 1} 次尝试（共 {args.retry} 次）...")
            time.sleep(args.interval)

        try:
            summary = checker.run_checks(args.verbose)

            # 如果健康，退出循环
            if summary["overall_status"] == "healthy":
                sys.exit(0)
            else:
                # 最后一次尝试仍然失败
                if attempt == args.retry - 1:
                    sys.exit(1)

        except Exception as e:
            logger.error(f"检查失败: {e}")
            if attempt == args.retry - 1:
                sys.exit(1)

    checker.close()


if __name__ == "__main__":
    main()