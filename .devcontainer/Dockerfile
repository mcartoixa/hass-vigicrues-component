FROM python:3.14

RUN echo 'Acquire::Retries "100";' > /etc/apt/apt.conf.d/99custom \
  && DEBIAN_FRONTEND=noninteractive apt-get update -qq \
  && DEBIAN_FRONTEND=noninteractive apt-get upgrade -qq \
  && DEBIAN_FRONTEND=noninteractive apt-get clean -qq \
  && rm -rf /var/lib/apt/lists/*
RUN DEBIAN_FRONTEND=noninteractive apt-get update -qq \
  && DEBIAN_FRONTEND=noninteractive apt-get install -q -y less sudo \
  && DEBIAN_FRONTEND=noninteractive apt-get clean -qq \
  && rm -rf /var/lib/apt/lists/*

# uv manages the virtual environment and the dependencies, with the Python of the image (within .python-version)
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /usr/local/bin/
# The uv cache and the virtual environment are on different file systems: copy instead of hard links
ENV UV_LINK_MODE=copy

ARG USERNAME=mcartoixa
ARG USER_UID=1000
ARG USER_GID=$USER_UID
RUN addgroup --gid $USER_GID $USERNAME \
  && adduser --uid $USER_UID --gid $USER_GID --disabled-password --gecos '' $USERNAME \
  && adduser $USERNAME sudo \
  && echo '%sudo ALL=(ALL) NOPASSWD:ALL' >> /etc/sudoers

USER $USERNAME
RUN echo "PS1='\${debian_chroot:+(\$debian_chroot)}🐳 \[\\\\033[1;32m\]\u\[\\\\033[0m\]:\[\\\\033[1;34m\]\w\[\\\\033[0m\]|\[\\\\033[38;5;197m\] v\$(python3 --version | awk \"{ print \\\$2 }\")\[\\\\033[0m\]\$\[\\\\033[40;36m\]\$(git rev-parse --abbrev-ref HEAD 2>/dev/null)\[\\\\033[0m\]> '" >> ~/.bashrc \
  && mkdir -p ~/.claude ~/mnt ~/src
WORKDIR /home/$USERNAME/mnt


CMD ["/bin/sh"]
