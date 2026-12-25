#!/bin/sh
chmod +x ./agent
ln -s ./agent /usr/local/bin/agent
export AGENT_HOME=/home/demo/.agent
