"""
Setup script for YouTube AI Factory.
"""
from setuptools import setup, find_packages

setup(
    name="youtube_ai_factory",
    version="1.0.0",
    description="YouTube AI Factory - Autonomous Content Generation System",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "sqlalchemy>=2.0.0",
        "psycopg2-binary",
        "fastapi",
        "uvicorn",
        "pydantic",
        "python-dotenv",
    ],
)
