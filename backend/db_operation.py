from typing import List, Dict, Any
from langchain_core.tools import tool
from deerflow.skills.base import Skill, skill
import sqlite3
import os
from datetime import datetime

# ====================== 数据库基础配置（无需修改）======================
# 数据库文件路径（自动创建在项目根目录，不会丢失数据）
DB_PATH = os.path.join(os.path.expanduser("~/projects/deer-flow"), "project_db.sqlite")


def get_db_connection() -> sqlite3.Connection:
    """获取数据库连接（封装，避免重复代码）"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # 支持按字段名读取数据，更友好
    return conn


def init_db() -> None:
    """自动初始化数据库和数据表（启动时自动执行，无需手动操作）"""
    conn = get_db_connection()
    cursor = conn.cursor()
    # 创建 project_process 表（和之前结构一致，新增字段适配实际业务）
    cursor.execute('''
                   CREATE TABLE IF NOT EXISTS project_process
                   (
                       id
                       INTEGER
                       PRIMARY
                       KEY
                       AUTOINCREMENT,
                       task_name
                       TEXT
                       NOT
                       NULL
                       COMMENT
                       '任务名称',
                       status
                       TEXT
                       DEFAULT
                       'pending'
                       COMMENT
                       '任务状态：pending-待执行、running-执行中、completed-已完成、failed-失败',
                       result
                       TEXT
                       COMMENT
                       '任务执行结果',
                       created_at
                       TIMESTAMP
                       DEFAULT
                       CURRENT_TIMESTAMP
                       COMMENT
                       '创建时间',
                       updated_at
                       TIMESTAMP
                       DEFAULT
                       CURRENT_TIMESTAMP
                       COMMENT
                       '更新时间'
                   )
                   ''')
    conn.commit()
    conn.close()


# 程序启动时自动初始化数据库（仅执行一次，无副作用）
init_db()


# ====================== 官方规范 Skill 封装（核心）======================
@skill(
    name="db_operation",  # 工具唯一标识（不可重复）
    display_name="数据库操作工具",  # 前端显示名称（可自定义）
    description="用于操作 project_process 项目进度表，支持查询、新增、修改、删除任务数据，无需手动写SQL，AI可自主调用",
    supports_vision=False,  # 不支持视觉，无需修改
    supports_thinking=True,  # 支持思考模式，适配 DeerFlow 逻辑
)
class DatabaseOperationSkill(Skill):
    """官方规范的数据库操作 Skill，继承自 DeerFlow 原生 Skill 类，避免冲突"""

    @tool
    def query_task(self, task_id: int = None, status: str = None) -> str:
        """
        查询项目任务（AI可自主调用，无需手动写SQL）
        支持查询单个任务、指定状态的任务，默认查询所有任务
        Args:
            task_id: 任务ID（可选），传入则查询指定ID的任务
            status: 任务状态（可选），可选值：pending、running、completed、failed
        Returns:
            查询结果（格式化输出，便于AI识别）
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            if task_id:
                # 查询单个任务
                cursor.execute("SELECT * FROM project_process WHERE id = ?", (task_id,))
            elif status:
                # 查询指定状态的任务
                cursor.execute("SELECT * FROM project_process WHERE status = ?", (status,))
            else:
                # 默认查询所有任务，按创建时间倒序
                cursor.execute("SELECT * FROM project_process ORDER BY created_at DESC")

            rows = [dict(row) for row in cursor.fetchall()]
            conn.close()

            if not rows:
                return "查询结果为空，暂无相关任务数据"
            # 格式化输出，AI更容易识别
            result = f"查询成功，共 {len(rows)} 条数据：\n"
            for row in rows:
                result += f"任务ID：{row['id']} | 任务名称：{row['task_name']} | 状态：{row['status']} | 创建时间：{row['created_at']}\n"
            return result
        except Exception as e:
            return f"查询任务失败：{str(e)}（请检查参数是否正确）"

    @tool
    def add_task(self, task_name: str, status: str = "pending") -> str:
        """
        新增项目任务（AI可自主调用，无需手动写SQL）
        Args:
            task_name: 任务名称（必填，不可为空）
            status: 任务状态（可选，默认 pending，可选值：pending、running、completed、failed）
        Returns:
            执行结果（包含新增任务的ID）
        """
        if not task_name:
            return "新增任务失败：任务名称不能为空"

        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            # 插入数据，返回新增任务的ID
            cursor.execute(
                "INSERT INTO project_process (task_name, status) VALUES (?, ?)",
                (task_name, status)
            )
            conn.commit()
            task_id = cursor.lastrowid
            conn.close()
            return f"新增任务成功！任务ID：{task_id}，任务名称：{task_name}，状态：{status}"
        except Exception as e:
            return f"新增任务失败：{str(e)}"

    @tool
    def update_task(self, task_id: int, status: str = None, result: str = None) -> str:
        """
        更新项目任务（AI可自主调用，无需手动写SQL）
        可单独更新状态、单独更新结果，或同时更新两者
        Args:
            task_id: 任务ID（必填，必须存在）
            status: 任务状态（可选），可选值：pending、running、completed、failed
            result: 任务执行结果（可选），描述任务执行情况
        Returns:
            执行结果
        """
        if not task_id:
            return "更新任务失败：任务ID不能为空"

        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            # 先检查任务是否存在
            cursor.execute("SELECT id FROM project_process WHERE id = ?", (task_id,))
            if not cursor.fetchone():
                conn.close()
                return f"更新任务失败：未找到ID为 {task_id} 的任务"

            # 构造更新语句（避免无用字段更新）
            update_fields = []
            params = []
            if status:
                update_fields.append("status = ?")
                params.append(status)
            if result:
                update_fields.append("result = ?")
                params.append(result)
            # 强制更新时间
            update_fields.append("updated_at = CURRENT_TIMESTAMP")

            if not update_fields:
                conn.close()
                return "更新任务失败：未指定需要更新的字段（状态或结果）"

            sql = f"UPDATE project_process SET {', '.join(update_fields)} WHERE id = ?"
            params.append(task_id)
            cursor.execute(sql, params)
            conn.commit()
            conn.close()
            return f"更新任务成功！任务ID：{task_id}，已更新字段：{', '.join([f.strip(' = ?') for f in update_fields[:-1]])}"
        except Exception as e:
            return f"更新任务失败：{str(e)}"

    @tool
    def delete_task(self, task_id: int) -> str:
        """
        删除项目任务（AI可自主调用，无需手动写SQL）
        Args:
            task_id: 任务ID（必填，必须存在）
        Returns:
            执行结果
        """
        if not task_id:
            return "删除任务失败：任务ID不能为空"

        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            # 先检查任务是否存在
            cursor.execute("SELECT id FROM project_process WHERE id = ?", (task_id,))
            if not cursor.fetchone():
                conn.close()
                return f"删除任务失败：未找到ID为 {task_id} 的任务"

            cursor.execute("DELETE FROM project_process WHERE id = ?", (task_id,))
            conn.commit()
            conn.close()
            return f"删除任务成功！任务ID：{task_id}"
        except Exception as e:
            return f"删除任务失败：{str(e)}"
