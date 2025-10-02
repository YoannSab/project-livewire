/**
 * Copyright 2025 Google LLC
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

export class StreamingTTS {
    constructor(audioContext) {
        this.context = audioContext;
        this.sampleRate = 24000;
        this.audioQueue = [];
        this.isPlaying = false;
        this.currentSource = null;
        this.gainNode = this.context.createGain();
        this.gainNode.connect(this.context.destination);
        this.onComplete = () => {};
        this.nextBufferScheduledTime = 0;
        this.isStreamingComplete = false;
    }

    addAudioChunk(audioData) {
        // Convert base64 to PCM16
        const arrayBuffer = this.base64ToArrayBuffer(audioData);
        const uint8Array = new Uint8Array(arrayBuffer);
        
        // Convert PCM16 to Float32
        const float32Array = new Float32Array(uint8Array.length / 2);
        const dataView = new DataView(uint8Array.buffer);

        for (let i = 0; i < uint8Array.length / 2; i++) {
            try {
                const int16 = dataView.getInt16(i * 2, true);
                float32Array[i] = int16 / 32768;
            } catch (e) {
                console.error('Error converting audio data:', e);
                return;
            }
        }

        // Create audio buffer
        const audioBuffer = this.context.createBuffer(1, float32Array.length, this.sampleRate);
        audioBuffer.getChannelData(0).set(float32Array);

        // Add to queue
        this.audioQueue.push(audioBuffer);
        console.log(`Added audio chunk to queue. Queue length: ${this.audioQueue.length}`);

        // Start playing if not already playing
        if (!this.isPlaying) {
            this.startPlayback();
        }
    }

    async startPlayback() {
        if (this.context.state === 'suspended') {
            await this.context.resume();
        }

        this.isPlaying = true;
        this.nextBufferScheduledTime = this.context.currentTime;
        this.playNextBuffer();
    }

    playNextBuffer() {
        if (this.audioQueue.length === 0) {
            if (this.isStreamingComplete) {
                this.isPlaying = false;
                this.onComplete();
                console.log('Streaming TTS playback completed');
            }
            return;
        }

        const audioBuffer = this.audioQueue.shift();
        const source = this.context.createBufferSource();
        source.buffer = audioBuffer;
        source.connect(this.gainNode);

        // Store current source
        if (this.currentSource) {
            try {
                this.currentSource.disconnect();
            } catch (e) {
                // Ignore disconnection errors
            }
        }
        this.currentSource = source;

        // Schedule the next buffer to play when this one ends
        const bufferDuration = audioBuffer.length / this.sampleRate;
        const startTime = Math.max(this.nextBufferScheduledTime, this.context.currentTime);
        
        source.onended = () => {
            console.log('Audio buffer finished playing');
            this.playNextBuffer();
        };

        // Start playing
        source.start(startTime);
        this.nextBufferScheduledTime = startTime + bufferDuration;
        
        console.log(`Playing audio buffer (duration: ${bufferDuration.toFixed(2)}s, queue remaining: ${this.audioQueue.length})`);
    }

    markStreamingComplete() {
        this.isStreamingComplete = true;
        console.log('Streaming TTS marked as complete');
        
        // If no more buffers to play, call complete immediately
        if (this.audioQueue.length === 0 && !this.isPlaying) {
            this.onComplete();
        }
    }

    stop() {
        this.isPlaying = false;
        this.isStreamingComplete = false;
        
        if (this.currentSource) {
            try {
                this.currentSource.stop();
                this.currentSource.disconnect();
            } catch (e) {
                // Ignore if already stopped
            }
        }
        
        this.audioQueue = [];
        this.nextBufferScheduledTime = 0;
        
        // Fade out
        this.gainNode.gain.linearRampToValueAtTime(0, this.context.currentTime + 0.1);
        
        setTimeout(() => {
            this.gainNode.disconnect();
            this.gainNode = this.context.createGain();
            this.gainNode.connect(this.context.destination);
        }, 200);
    }

    base64ToArrayBuffer(base64) {
        const binaryString = atob(base64);
        const length = binaryString.length;
        const bytes = new Uint8Array(length);
        for (let i = 0; i < length; i++) {
            bytes[i] = binaryString.charCodeAt(i);
        }
        return bytes.buffer;
    }
}