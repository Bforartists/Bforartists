#!/bin/bash
VR=$PUPPET_WORK/variety
case $1 in quad) echo $VR/quadruped/review/launch_auto2.json;; tube) echo $VR/tube/review/launch_T12_review.json;; mixamo) echo $VR/mixamo/launch.json;; cloudrig) echo $VR/cloudrig/launch.json;; arp) echo $VR/arp/launch.json;; rigcreator) echo $VR/rigcreator/launch.json;; esac
