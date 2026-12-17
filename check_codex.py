from model import call

if __name__ == "__main__":
    reply = call("Reply only DATAPILOT_OK. Do not use tools.")
    if reply != "DATAPILOT_OK":
        raise SystemExit("模型未按预期返回检测标识。")
    print(reply)
