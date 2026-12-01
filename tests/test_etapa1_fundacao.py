"""Testes unitários da Etapa 1 (pacote base e configurações ENL)."""

import tempfile
import unittest
from pathlib import Path

import enterprise_news
from enterprise_news.config import Settings, load_dotenv_file


class TestEtapa1Fundacao(unittest.TestCase):
    def test_package_import_and_version(self) -> None:
        self.assertEqual(enterprise_news.__version__, "0.1.0")
        self.assertIs(enterprise_news.Settings, Settings)

    def test_settings_defaults_and_urls(self) -> None:
        settings = Settings.from_env(environ={}, dotenv_path=None)
        self.assertEqual(
            settings.rabbitmq_amqp_url,
            "amqp://enl_usuario:enl_senha_dev@127.0.0.1:5673/enl_vhost",
        )
        self.assertEqual(
            settings.rabbitmq_management_url,
            "http://127.0.0.1:15673",
        )
        self.assertEqual(
            settings.postgres_dsn,
            "postgresql://enl_postgres:enl_postgres_dev@127.0.0.1:5433/enl_operacional",
        )
        self.assertEqual(settings.storage_endpoint_url, "http://127.0.0.1:9010")

    def test_settings_overrides_and_dotenv_loading(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env"
            env_file.write_text(
                "\n".join(
                    [
                        "# comentário",
                        "ENL_POSTGRES_DB=custom_db",
                        "ENL_POSTGRES_PORT=5544",
                        "ENL_STORAGE_USE_SSL=true",
                    ]
                ),
                encoding="utf-8",
            )
            parsed = load_dotenv_file(env_file)
            self.assertEqual(parsed["ENL_POSTGRES_DB"], "custom_db")

            settings = Settings.from_env(
                environ={"ENL_POSTGRES_HOST": "enl_postgres"},
                dotenv_path=env_file,
            )
            self.assertEqual(settings.postgres_host, "enl_postgres")
            self.assertEqual(settings.postgres_port, 5544)
            self.assertEqual(settings.postgres_db, "custom_db")
            self.assertEqual(settings.storage_endpoint_url, "https://127.0.0.1:9010")


if __name__ == "__main__":
    unittest.main()

