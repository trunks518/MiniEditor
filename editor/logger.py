
class Logger:
    TYPES = {
        "system": "[EDITOR]",
        "error": "[EDITOR ERROR]",
        "info": "[EDITOR INFO]",
    }

    @classmethod
    def Log(cls, type:str, message:str, use_timestamp:bool = False):
        log_level:str = "[EDITOR]"
        ts:str = ""
        try:
            log_level = cls.TYPES[type]
        except:
            pass
        

        print(f"{ts} {log_level} {message}")