from setuptools import setup, find_packages

setup(
    # 【关键】包名，必须是 vnpy_mydata，和 import_module("vnpy_mydata") 对应
    name="vnpy_aksare_plusplus",
    version="1.0.0",
    author="YangLei",
    author_email="yl_126_mail@126.com",
    description="VeighNa akshare Datafeed数据源插件",
    long_description="适配VeighNa框架的自定义datafeed数据服务插件",
    long_description_content_type="text/markdown",
    url="",

    # 自动扫描所有带 __init__.py 的包，这里会自动找到 vnpy_mydata
    packages=find_packages(),

    # 依赖
    install_requires=[
        "vnpy>=4.5.0",
        "akshare>=1.18.40",  
        "numpy>=2.5.4",
        "pandas>=3.1.1"
    ],

    # Python版本限制，VeighNa一般 >=3.10
    python_requires=">=3.10",

    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ]
)
