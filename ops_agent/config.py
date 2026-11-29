"""项目配置。

原则：所有"会随环境变化"的东西都集中在这里。
不要在业务代码里直接读 os.environ，也不要硬编码路径。
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根目录：config.py 在 ops_agent/ 下，所以往上一级
ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # env_file 指向项目根的 .env；extra="ignore" 允许 .env 里有其他变量
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    # 字段名 -> 环境变量名自动大写：deepseek_api_key -> DEEPSEEK_API_KEY
    deepseek_api_key: str = ""
    ops_model: str = "deepseek-chat"
    ops_base_url: str = "https://api.deepseek.com/v1"

    # 数据目录固定指向项目内，避免依赖当前工作目录
    data_dir: Path = ROOT / "data"

    # RAG 相关
    chroma_dir: Path = ROOT / "data" / "chroma"
    runbooks_dir: Path = ROOT / "docs" / "runbooks"
    # 优先用项目内的本地模型，没有就退回模型名（会联网下载）
    embed_model: str = str(ROOT / ".models" / "bge-small-zh-v1.5")
    # 向量维度必须和嵌入模型一致，bge-small-zh 是 512
    embed_dim: int = 512

    # 向量库选择：chroma 或 milvus
    # 换实现只改这里，业务代码不动
    vector_store: str = "chroma"

    # Milvus 连接（vector_store=milvus 时生效）
    milvus_host: str = "127.0.0.1"
    milvus_port: int = 19530


# 全局单例：其它模块直接 import settings 即可
settings = Settings()
