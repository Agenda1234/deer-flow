import json
import pymysql
from langchain.tools import tool
from pymysql.cursors import DictCursor
from deerflow.config import get_app_config


def _get_db_connection():
    """
    【官方同款】从 DeerFlow 配置中心读取数据库配置
    对应 web_search 读取 tavily api_key 的逻辑
    """
    # 读取工具配置（配置名：db_operation）
    config = get_app_config().get_tool_config("db_operation")
    # 默认配置
    db_config = {
        "host": "localhost",
        "port": 3306,
        "user": "root",
        "password": "duyicheng11!",
        "database": "project_db",
        "charset": "utf8mb4"
    }
    # 用配置文件覆盖默认值
    if config is not None and config.model_extra:
        for key in db_config:
            if key in config.model_extra:
                db_config[key] = config.model_extra.get(key)

    # 创建数据库连接
    return pymysql.connect(
        **db_config,
        cursorclass=DictCursor
    )


@tool("db_operation", parse_docstring=True)
def db_operation(sql: str, query_type: str = "select") -> str:
    """
    执行 MySQL 数据库增删改查操作
    默认操作库：project_db，默认操作表：project_process

    Args:
        sql: 要执行的SQL语句
        query_type: 操作类型 select/insert/update/delete
    """
    try:
        # 获取连接（官方同款私有方法）
        conn = _get_db_connection()
        cursor = conn.cursor()

        # 执行SQL
        cursor.execute(sql)

        # 处理结果
        if query_type.lower() == "select":
            result = cursor.fetchall()
        else:
            conn.commit()
            result = {
                "affected_rows": cursor.rowcount,
                "msg": "执行成功"
            }

        # 关闭连接
        cursor.close()
        conn.close()

        # 官方同款格式化JSON返回
        return json.dumps(result, indent=2, ensure_ascii=False)

    except Exception as e:
        error_msg = f"数据库操作失败: {str(e)}"
        return json.dumps({"error": error_msg}, ensure_ascii=False)


@tool("db_query_process", parse_docstring=True)
def db_query_process(id: int = None) -> str:
    """
    【专用工具】查询 project_process 表数据
    不传ID则查询全部，传ID则精准查询

    Args:
        id: 流程ID（可选）
    """
    try:
        conn = _get_db_connection()
        cursor = conn.cursor()

        if id:
            sql = "SELECT * FROM project_process WHERE id = %s"
            cursor.execute(sql, (id,))
        else:
            sql = "SELECT * FROM project_process LIMIT 10"
            cursor.execute(sql)

        result = cursor.fetchall()
        cursor.close()
        conn.close()

        return json.dumps(result, indent=2, ensure_ascii=False)

    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)