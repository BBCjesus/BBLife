"""Fixed public image references shared by installation validation."""
import re


def validate_image(reference, installer=False):
    package = 'bblife-installer' if installer else 'bblife'
    if not re.fullmatch(r'ghcr\.io/bbcjesus/' + package + r'@sha256:[0-9a-f]{64}', reference):
        raise ValueError('镜像必须是指定 GHCR 包的固定 SHA256 摘要引用。')


def validate_source(source):
    if not re.fullmatch(r'[0-9a-f]{40}', source):
        raise ValueError('镜像来源必须是完整的受审 Git 提交号。')
