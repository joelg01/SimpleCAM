class CycleHelper:
    def str_to_float(self, s):
        sign = 1
        if s == "":
            s = "0.0"
        if s[0] == "-":
            sign = -1
            s = s[1:] if len(s) > 0 else s
        if s == "":
            s = "0.0"
        f = float(s) * sign
        return f

    def set_transparency(self, highlight):
        if highlight:
            return 200
        else:
            return 100
