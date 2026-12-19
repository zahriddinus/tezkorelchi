from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from bot.utils.timeutils import utcnow


class Base(DeclarativeBase):
    pass


class TaskStatus:
    ACTIVE = "active"
    DONE = "done"
    DELETED = "deleted"  # ↩️ bilan qaytarsa bo'ladi, bir kundan keyin butunlay o'chadi


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # Telegram ID
    full_name: Mapped[str] = mapped_column(String(255))
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)  # guruhda @Vali ni topish uchun
    timezone: Mapped[str] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(8), default="uz")  # bot/i18n.py dagi til
    # Qat'iy rejim: javob bermaguncha har nag_interval daqiqada, nag_count martagacha takrorlash
    nag_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    nag_interval: Mapped[int] = mapped_column(Integer, default=3)
    nag_count: Mapped[int] = mapped_column(Integer, default=5)
    # Ish nomini o'qib beradigan ovoz (services/tts.py dagi kalit), bo'sh = o'chirilgan
    voice: Mapped[str] = mapped_column(String(16), default="")
    # Xulosalar vaqti (foydalanuvchi vaqtida), soat -1 = o'chirilgan. date: oxirgi yuborilgan kun
    digest_hour: Mapped[int] = mapped_column(Integer, default=7)
    digest_minute: Mapped[int] = mapped_column(Integer, default=0)
    digest_date: Mapped[str] = mapped_column(String(10), default="")
    evening_hour: Mapped[int] = mapped_column(Integer, default=21)
    evening_minute: Mapped[int] = mapped_column(Integer, default=0)
    evening_date: Mapped[str] = mapped_column(String(10), default="")
    # Budilnik ovozi haqidagi taklif yana necha marta ko'rsatiladi
    sound_tips_left: Mapped[int] = mapped_column(Integer, default=3)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True)  # UTC
    status: Mapped[str] = mapped_column(String(16), default=TaskStatus.ACTIVE, index=True)
    done_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # bir martalik ish uchun
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Chatdagi oxirgi eslatma xabari: yangisi kelganda o'chiriladi
    reminder_message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    nag: Mapped[bool] = mapped_column(Boolean, default=True)  # shu ish uchun qat'iy rejim
    # Takrorlanish qoidasi (utils/recurrence.py), bo'sh = bir martalik. due_at doim navbatdagi vaqt
    recurrence: Mapped[str] = mapped_column(String(32), default="")
    offsets: Mapped[str] = mapped_column(String(64), default="")  # "120,60,0": keyingi safar uchun
    # "📨 Ulashish" havolasidagi maxfiy kalit (birinchi ulashilganda yaratiladi)
    share_token: Mapped[str | None] = mapped_column(String(24), nullable=True, index=True)
    # Guruhda: ish kimga topshirilgan va kim topshirgan. ID noma'lum bo'lsa (odam botga hali yozmagan),
    # username bo'yicha taniladi va birinchi tugma bosganda ID yoziladi
    assignee_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    assignee_username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    assignee_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    creator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User] = relationship(lazy="joined")
    reminders: Mapped[list[Reminder]] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="Reminder.remind_at",
    )


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    # Ish vaqtidan necha daqiqa oldin. 0 = aynan vaqtida, None = "keyinroq eslat" (snooze)
    offset_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    remind_at: Mapped[datetime] = mapped_column(DateTime, index=True)  # UTC
    sent: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    # 0 = oddiy eslatma, 1, 2, ... = qat'iy rejimdagi takror raqami
    attempt: Mapped[int] = mapped_column(Integer, default=0)

    task: Mapped[Task] = relationship(back_populates="reminders", lazy="joined")


class Occurrence(Base):
    """Takrorlanuvchi ishning o'tgan safari: bajarildimi yoki yo'q (kechki hisobot uchun).

    Ishning o'zida faqat navbatdagi vaqt turadi, shuning uchun o'tganlari shu yerda saqlanadi.
    """

    __tablename__ = "occurrences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    title: Mapped[str] = mapped_column(String(255))
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True)  # UTC
    done_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # None = bajarilmadi


class Counter(Base):
    """Kunlik hisoblagich, masalan, bugun nechta ovozli xabar matnga aylantirildi."""

    __tablename__ = "counters"

    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True)  # YYYY-MM-DD
    value: Mapped[int] = mapped_column(Integer, default=0)
