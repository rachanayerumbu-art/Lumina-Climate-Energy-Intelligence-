
from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey
from sqlalchemy.orm import relationship

from .business_database import Base


class Business(Base):
    __tablename__ = "businesses"

    id = Column(Integer, primary_key=True, index=True)
    business_name = Column(String, nullable=False)
    business_category = Column(String, nullable=False)
    location = Column(String, nullable=False)
    operating_hours_per_day = Column(Float, nullable=False)
    working_days_per_month = Column(Integer, nullable=False)
    monthly_budget = Column(Float, nullable=False)

    appliances = relationship(
        "Appliance",
        back_populates="business",
        cascade="all, delete-orphan"
    )


class Appliance(Base):
    __tablename__ = "appliances"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    power_watts = Column(Float, nullable=False)
    hours_per_day = Column(Float, nullable=False)
    days_per_month = Column(Integer, nullable=False)
    duty_cycle = Column(Float, nullable=False)
    is_essential = Column(Boolean, default=True)

    business_id = Column(
        Integer,
        ForeignKey("businesses.id"),
        nullable=False
    )

    business = relationship(
        "Business",
        back_populates="appliances"
    )
