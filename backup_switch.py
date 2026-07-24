from netmiko import ConnectHandler
from config import SWITCH

from datetime import datetime
import os


def backup_switch():
    """
    Realiza o backup da configuração do switch Cisco.

    Retorna:
        (True, caminho_do_arquivo) em caso de sucesso.
        (False, mensagem_de_erro) em caso de erro.
    """

    try:

        print("Conectando ao switch...")

        connection = ConnectHandler(**SWITCH)

        connection.enable()

        print("Obtendo hostname...")

        hostname_output = connection.send_command(
            "show run | include hostname"
        )

        hostname = hostname_output.split()[1]

        print(f"Hostname encontrado: {hostname}")

        print("\nRealizando backup da configuração...")

        running_config = connection.send_command(
            "show running-config",
            read_timeout=120
        )

        # Cria a pasta backups caso ela não exista
        os.makedirs("backups", exist_ok=True)

        # Data e hora para o nome do arquivo
        data_hora = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        # Nome do arquivo
        arquivo = f"backups/{hostname}_{data_hora}.cfg"

        # Salva o backup
        with open(arquivo, "w", encoding="utf-8") as backup:
            backup.write(running_config)

        connection.disconnect()

        print("\n===================================")
        print("Backup realizado com sucesso!")
        print(f"Arquivo salvo em:")
        print(arquivo)
        print("===================================")

        return True, arquivo

    except Exception as erro:

        print("\n===================================")
        print("ERRO DURANTE O BACKUP")
        print("===================================")
        print(type(erro).__name__)
        print(erro)

        return False, str(erro)