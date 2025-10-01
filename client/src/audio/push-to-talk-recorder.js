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

export class PushToTalkRecorder {
    constructor(audioContext) {
        this.audioContext = audioContext;
        this.mediaRecorder = null;
        this.audioChunks = [];
        this.isRecording = false;
        this.stream = null;
        
        // Callbacks
        this.onRecordingStart = () => {};
        this.onRecordingStop = () => {};
        this.onAudioData = () => {};
        this.onError = () => {};
    }

    async initialize() {
        try {
            // Request microphone access
            this.stream = await navigator.mediaDevices.getUserMedia({ 
                audio: {
                    sampleRate: 24000,
                    channelCount: 1,
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true
                } 
            });
            
            console.log('Microphone access granted');
            return true;
        } catch (error) {
            console.error('Error accessing microphone:', error);
            this.onError('Microphone access denied or not available');
            return false;
        }
    }

    async startRecording() {
        if (this.isRecording) {
            console.warn('Recording already in progress');
            return;
        }

        if (!this.stream) {
            const initialized = await this.initialize();
            if (!initialized) return;
        }

        try {
            // Clear previous chunks
            this.audioChunks = [];

            // Create MediaRecorder with optimal settings
            const options = {
                mimeType: 'audio/webm;codecs=opus',
                audioBitsPerSecond: 48000
            };

            // Fallback if webm/opus is not supported
            if (!MediaRecorder.isTypeSupported(options.mimeType)) {
                options.mimeType = 'audio/mp4';
            }

            this.mediaRecorder = new MediaRecorder(this.stream, options);

            this.mediaRecorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    this.audioChunks.push(event.data);
                }
            };

            this.mediaRecorder.onstop = () => {
                this.processRecordedAudio();
            };

            this.mediaRecorder.onerror = (event) => {
                console.error('MediaRecorder error:', event.error);
                this.onError('Recording error: ' + event.error);
            };

            // Start recording
            this.mediaRecorder.start();
            this.isRecording = true;
            
            console.log('Recording started');
            this.onRecordingStart();

        } catch (error) {
            console.error('Error starting recording:', error);
            this.onError('Failed to start recording: ' + error.message);
        }
    }

    stopRecording() {
        if (!this.isRecording || !this.mediaRecorder) {
            console.warn('No active recording to stop');
            return;
        }

        try {
            this.mediaRecorder.stop();
            this.isRecording = false;
            
            console.log('Recording stopped');
            this.onRecordingStop();

        } catch (error) {
            console.error('Error stopping recording:', error);
            this.onError('Failed to stop recording: ' + error.message);
        }
    }

    async processRecordedAudio() {
        if (this.audioChunks.length === 0) {
            console.warn('No audio data recorded');
            return;
        }

        try {
            // Create blob from recorded chunks
            const audioBlob = new Blob(this.audioChunks, { 
                type: this.mediaRecorder.mimeType 
            });

            // Convert to ArrayBuffer
            const arrayBuffer = await audioBlob.arrayBuffer();
            
            // Decode audio data
            const audioBuffer = await this.audioContext.decodeAudioData(arrayBuffer);
            
            // Convert to PCM 16-bit format expected by the server
            const pcmData = this.convertToPCM16(audioBuffer);
            
            // Convert to base64
            const base64Audio = this.arrayBufferToBase64(pcmData);
            
            console.log('Processed audio data, size:', pcmData.byteLength);
            this.onAudioData(base64Audio);

        } catch (error) {
            console.error('Error processing audio:', error);
            this.onError('Failed to process audio: ' + error.message);
        }
    }

    convertToPCM16(audioBuffer) {
        // Get the first channel (mono)
        const channelData = audioBuffer.getChannelData(0);
        
        // Convert float32 samples to 16-bit PCM
        const pcm16 = new Int16Array(channelData.length);
        
        for (let i = 0; i < channelData.length; i++) {
            // Clamp to [-1, 1] and convert to 16-bit integer
            const sample = Math.max(-1, Math.min(1, channelData[i]));
            pcm16[i] = sample < 0 ? sample * 0x8000 : sample * 0x7FFF;
        }
        
        return pcm16.buffer;
    }

    arrayBufferToBase64(buffer) {
        const bytes = new Uint8Array(buffer);
        let binary = '';
        for (let i = 0; i < bytes.byteLength; i++) {
            binary += String.fromCharCode(bytes[i]);
        }
        return btoa(binary);
    }

    cleanup() {
        if (this.mediaRecorder && this.isRecording) {
            this.stopRecording();
        }
        
        if (this.stream) {
            this.stream.getTracks().forEach(track => {
                track.stop();
            });
            this.stream = null;
        }
        
        this.audioChunks = [];
        console.log('PushToTalkRecorder cleaned up');
    }
}