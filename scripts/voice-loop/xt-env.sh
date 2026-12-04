# Source this to build the i.MX8MP firmware with the Cadence xt-clang toolchain.
#
# Why: the Zephyr SDK compiler emits soft float and no HiFi4 code. With xt-clang the float AEC
# costs about 61k cycles per 1 ms tick instead of 352k, the float NS 36k instead of 145k to 225k.
#
# Install once from the NXP imx-audio-toolchain repository (it holds the Cadence tools):
#   cd imx-audio-toolchain && bash setup_toolchain.sh imx8m    # RI-2023.11, hifi4_mscale_v2_0_2_prod
# Point IMX_AUDIO_TOOLCHAIN at the clone (default $HOME/imx-audio-toolchain).
# The compiler needs a license: export LM_LICENSE_FILE as setup_toolchain.sh describes before sourcing this.
#
# xtensa-build-zephyr.py uses xt-clang when XTENSA_TOOLS_ROOT is set, the Zephyr SDK otherwise.

: "${IMX_AUDIO_TOOLCHAIN:=$HOME/imx-audio-toolchain}"
if [ -x "$IMX_AUDIO_TOOLCHAIN/Xtensa_Tool/tools/RI-2023.11-linux/XtensaTools/bin/xt-clang" ]; then
	export XTENSA_TOOLS_ROOT="$IMX_AUDIO_TOOLCHAIN/Xtensa_Tool"
	# glibc 2.41 and later refuse libXtensaCodeGen.so, which asks for an executable stack
	export GLIBC_TUNABLES="${GLIBC_TUNABLES:+$GLIBC_TUNABLES:}glibc.rtld.execstack=2"
	[ -n "${LM_LICENSE_FILE:-}" ] || echo "xt-env.sh: LM_LICENSE_FILE is not set, the compiler will not find a license" >&2
else
	echo "xt-env.sh: no xt-clang under $IMX_AUDIO_TOOLCHAIN, building with the Zephyr SDK compiler;" \
	     "add -o app/imx8mp_voice_gnu.conf" >&2
fi
