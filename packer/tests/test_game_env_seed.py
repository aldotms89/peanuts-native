"""Run the host's environment initialization and seeding with recording guest setters."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HOST = Path(__file__).resolve().parents[2] / 'engine/host'

STUBS = r"""
#define _POSIX_C_SOURCE 200809L
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define DM_GAME_ENV "A=first B=x=y"
#define LOG(...) ((void)0)
#define die(...) abort()

static int sdk_set(const char *key, const char *value, int overwrite) {
    printf("SDK %s %s %d\n", key, value, overwrite);
    return 0;
}
static int sdl_set(const char *key, const char *value, int overwrite) {
    printf("SDL %s %s %d\n", key, value, overwrite);
    return 0;
}
static void *guest_sym(const char *name) {
    if (!strcmp(name, "setenv")) return sdk_set;
    if (!strcmp(name, "SDL_setenv_unsafe")) return sdl_set;
    return NULL;
}
"""


class GameEnvSeed(unittest.TestCase):
    def test_guest_setters(self):
        src = (HOST / 'hle_os.c').read_text()
        start = src.index('static const char **g_env_kv')
        end = src.index('HLE_FORCE("getenv"', start)
        main = 'int main(void) { dm_game_env_seed(0); dm_game_env_seed(1); }'
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'seed'
            subprocess.run(['cc', '-std=c11', '-pthread', '-x', 'c', '-', '-o', exe],
                           input=STUBS + src[start:end] + main, text=True, check=True)
            env = os.environ.copy()
            env.pop('DM_GAME_ENV', None)
            self.assertEqual(subprocess.check_output([exe], env=env, text=True).splitlines(),
                             ['SDK A first 0', 'SDK B x=y 0', 'SDL A first 0', 'SDL B x=y 0'])
            env['DM_GAME_ENV'] = 'C=override'
            self.assertEqual(subprocess.check_output([exe], env=env, text=True).splitlines(),
                             ['SDK C override 0', 'SDL C override 0'])
            env['DM_GAME_ENV'] = ''
            self.assertEqual(subprocess.check_output([exe], env=env), b'')


if __name__ == '__main__':
    unittest.main()
