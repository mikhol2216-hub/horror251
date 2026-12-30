import os, sys, traceback
if getattr(sys, 'frozen', False):
    os.chdir(os.path.dirname(sys.executable))
else:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.getcwd())
if __name__ == '__main__':
    try:
        import game
        game.run()
    except SystemExit:
        raise
    except BaseException:
        with open('error.txt', 'w', encoding='utf-8') as f:
            traceback.print_exc(file=f)
        traceback.print_exc()
        try:
            input('Ошибка записана в error.txt. Нажмите Enter...')
        except Exception:
            pass
