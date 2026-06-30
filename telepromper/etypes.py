class FileNotAllowError(Exception):
    def __init__(self, *args):
        if args:
            self.message = args[0]
        else:
            self.message = None

    def __str__(self):
        if self.message:
            return 'FileNotAllowError, {0} '.format(self.message)
        else:
            return 'FileNotAllowError mistake of format'