from netmiko import ConnectHandler
from config import SWITCH


def configure_switch(hostname, vlans):
    """
    Configura o hostname e as VLANs do switch.

    Parâmetros:
        hostname (str): Hostname desejado.
        vlans (list): Lista de tuplas (ID, Nome).

    Retorna:
        (True, logs) em caso de sucesso.
        (False, mensagem_erro) em caso de erro.
    """

    logs = []

    try:

        logs.append("Conectando ao switch...")

        connection = ConnectHandler(**SWITCH)

        connection.enable()

        logs.append("Conectado com sucesso!")

        config_commands = []

        config_commands.append(f"hostname {hostname}")

        for vlan_id, vlan_nome in vlans:

            config_commands.append(f"vlan {vlan_id}")
            config_commands.append(f"name {vlan_nome}")

        logs.append("Aplicando configurações...")

        output = connection.send_config_set(config_commands)

        print(output)

        logs.append("Hostname configurado.")

        for vlan_id, vlan_nome in vlans:
            logs.append(f"VLAN {vlan_id} ({vlan_nome}) configurada.")

        logs.append("Salvando configuração...")

        output = connection.send_command(
            "write memory",
            expect_string=r"#",
            read_timeout=60
        )

        print(output)

        logs.append("Configuração salva na NVRAM.")

        connection.disconnect()

        logs.append("")
        logs.append("Operação concluída com sucesso!")

        print("\n===================================")
        print("Configuração concluída com sucesso!")
        print("===================================")

        return True, "\n".join(logs)

    except Exception as erro:

        print("\n===================================")
        print("ERRO DURANTE A CONFIGURAÇÃO")
        print("===================================")
        print(type(erro).__name__)
        print(erro)

        return False, str(erro)


if __name__ == "__main__":

    hostname = "SWITCH_AUTOMATIZADO"

    vlans = [
        (10, "VLAN_DADOS"),
        (20, "VLAN_VOZ"),
        (50, "VLAN_SEGURANCA"),
    ]

    sucesso, mensagem = configure_switch(hostname, vlans)

    print()
    print(mensagem)