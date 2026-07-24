from netmiko import ConnectHandler
from config import SWITCH


def validate_switch(hostname_desejado, vlans_desejadas):
    """
    Valida se o switch está com o hostname e VLANs esperadas.

    Parâmetros:
        hostname_desejado (str): Hostname esperado.
        vlans_desejadas (list): Lista de tuplas (ID, Nome).

    Retorna:
        (True, mensagem) se estiver tudo correto.
        (False, lista_de_erros) caso existam divergências.
    """

    try:

        print("Conectando ao switch...")

        connection = ConnectHandler(**SWITCH)

        connection.enable()

        print("Validando configuração...\n")

        erros = []

        # ==========================================
        # Validação do hostname
        # ==========================================

        hostname_output = connection.send_command(
            "show run | include ^hostname"
        )

        partes_hostname = hostname_output.split()

        if len(partes_hostname) < 2:
            erros.append(
                f"Não foi possível ler o hostname atual do switch. "
                f"Saída bruta: '{hostname_output.strip()}'"
            )
            hostname_atual = None
        else:
            hostname_atual = partes_hostname[1].strip()

        print(f"[DEBUG] Hostname esperado : '{hostname_desejado}'")
        print(f"[DEBUG] Hostname no switch: '{hostname_atual}'")

        if hostname_atual == hostname_desejado:

            print(f"✔ Hostname correto: {hostname_atual}")

        elif hostname_atual is not None:

            erros.append(
                f"Hostname incorreto. Atual: '{hostname_atual}' | Esperado: '{hostname_desejado}'"
            )

        # ==========================================
        # Validação das VLANs
        # ==========================================

        vlan_output = connection.send_command("show vlan brief")

        print("[DEBUG] Saída bruta de 'show vlan brief':")
        print(vlan_output)

        # Monta um dicionário {vlan_id: nome} com tudo que o switch
        # realmente tem, só de VLANs numéricas (ignora cabeçalho,
        # linhas de separador "----" e continuações de porta).
        vlans_no_switch = {}
        for linha in vlan_output.splitlines():
            partes = linha.split()
            if len(partes) < 2:
                continue
            try:
                vlan_id_encontrado = int(partes[0])
            except ValueError:
                continue
            vlans_no_switch[vlan_id_encontrado] = partes[1].strip()

        print(f"[DEBUG] VLANs interpretadas do switch: {vlans_no_switch}")

        for vlan_id, vlan_nome in vlans_desejadas:

            nome_no_switch = vlans_no_switch.get(vlan_id)

            print(f"[DEBUG] VLAN {vlan_id} -> esperado='{vlan_nome}' | "
                  f"no switch='{nome_no_switch}'")

            if nome_no_switch is None:

                erros.append(f"VLAN {vlan_id} não encontrada no switch.")

            elif nome_no_switch != vlan_nome:

                erros.append(
                    f"VLAN {vlan_id} possui nome '{nome_no_switch}' "
                    f"(esperado '{vlan_nome}')"
                )

            else:

                print(f"✔ VLAN {vlan_id} OK")

        connection.disconnect()

        print("\n===================================")

        if len(erros) == 0:

            print("VALIDAÇÃO CONCLUÍDA COM SUCESSO!")
            print("Toda a configuração está correta.")
            print("===================================")

            return True, "Validação concluída com sucesso!"

        else:

            print("FORAM ENCONTRADOS PROBLEMAS:\n")

            for erro in erros:
                print(f"❌ {erro}")

            print("===================================")

            return False, erros

    except Exception as erro:

        print("\n===================================")
        print("ERRO DURANTE A VALIDAÇÃO")
        print("===================================")
        print(type(erro).__name__)
        print(erro)

        return False, str(erro)