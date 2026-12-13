#!/bin/bash

error() {
    echo
    echo -e "\033[0;31m${1}\033[0m" >&2
}

# Git must be on the PATH for pygount (through GitPython)
if ! git --version; then
    error "Could not find Git"
    return 1
fi
if ! uv --version; then
    error "Could not find uv"
    return 1
fi
echo



if [ -f ./.env ]; then
    mapfile -t _vars < <(grep -a -v -e '^#' -e '^[[:space:]]*$' .env | tr -d '\r')
    if [ ${#_vars[@]} -gt 0 ]; then
        export "${_vars[@]}" || return 1
        printf '$%s\n' "${_vars[@]%%=*}"
        echo
    fi
    unset _vars
fi
