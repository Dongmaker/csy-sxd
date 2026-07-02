"""
SQLAlchemy 数据库模型和连接
使用 SQLite，后续改 MySQL 只需修改 DATABASE_URL
"""

import uuid
from sqlalchemy import create_engine, Column, String, Text, BigInteger, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Session, relationship

DATABASE_URL = "sqlite:///journal.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    content = Column(Text, default="")
    create_time = Column(BigInteger, nullable=False)  # 毫秒时间戳（用户可修改）
    update_time = Column(BigInteger, nullable=False)  # 记录最后修改时间

    photos = relationship("Photo", back_populates="record", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "content": self.content,
            "createTime": self.create_time,
            "updateTime": self.update_time,
            "photos": [p.filename for p in self.photos],
        }


class Photo(Base):
    __tablename__ = "photos"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    record_id = Column(String(36), ForeignKey("records.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String(255), nullable=False)

    record = relationship("Record", back_populates="photos")


def init_db():
    Base.metadata.create_all(engine)


def get_session():
    return Session(engine)
