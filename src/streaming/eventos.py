def validar(evento):
    """Devolve o motivo do erro, ou None se estiver tudo certo."""

    # 1. todos os campos existem?
    campos = ["id_evento", "criado_em", "id_municipio",
              "rede", "ano_meta", "nova_meta"]
    for campo in campos:
        if campo not in evento:
            return f"campo ausente: {campo}"

    # 2. os campos de texto são texto?
    for campo in ["id_evento", "criado_em", "id_municipio", "rede"]:
        if not isinstance(evento[campo], str):
            return f"{campo} deve ser uma string"

    # 3. o município tem 7 dígitos?
    if len(evento["id_municipio"]) != 7 or not evento["id_municipio"].isdigit():
        return f"id_municipio inválido: {evento['id_municipio']}"

    # 4. o ano é inteiro e está no intervalo?
    if not isinstance(evento["ano_meta"], int):
        return "ano_meta deve ser um número inteiro"
    if not (2024 <= evento["ano_meta"] <= 2030):
        return f"ano_meta inválido: {evento['ano_meta']}"

    # 5. a meta é número e está no intervalo?
    if not isinstance(evento["nova_meta"], (int, float)):
        return "nova_meta deve ser um número"
    if not (0 <= evento["nova_meta"] <= 100):
        return f"nova_meta inválida: {evento['nova_meta']}"

    return None


if __name__ == "__main__":
    teste = {
        "id_evento": "abc",
        "criado_em": "2026-12-29T15:00:00+00:00",
        "id_municipio": "3550308",
        "rede": "Municipal",
        "ano_meta": 2027,
        "nova_meta": 82.5,
    }
    print(validar(teste))