# 参与开发

欢迎提交问题和改进。修改前请保持插件只使用 MaiBot 与 maibot-plugin-sdk 的公开能力，不直接导入 MaiBot 内部 `src.*` 模块。

提交前请运行：

```bash
python -m unittest discover -s tests -v
python scripts/build_release.py
```

请不要提交 `config.toml`、真实账号、Token、密钥、聊天记录或其他运行时数据。
