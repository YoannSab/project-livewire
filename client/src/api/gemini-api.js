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

export class GeminiAPI {
    constructor(endpoint = null) {
        this.endpoint = endpoint;
        this.ws = null;
        this.isSpeaking = false;
        // Text chunk gathering
        this.currentTextChunks = '';
        this.currentTranscriptionChunks = '';
        this.isGatheringText = false;
        this.isGatheringTranscription = false;
        this.connect();
    }

    connect() {
        console.log('Initializing GeminiAPI with endpoint:', this.endpoint);
        this.ws = new WebSocket(this.endpoint);
        this.onReady = () => {};
        this.onAudioData = () => {};
        this.onTextContent = () => {};
        this.onTextChunk = () => {}; // New callback for individual chunks
        this.onTextComplete = () => {}; // New callback for complete text
        this.onError = () => {};
        this.onTurnComplete = () => {};
        this.onFunctionCall = () => {};
        this.onFunctionResponse = () => {};
        this.onInterrupted = () => {};
        this.onInputTranscription = () => {}; 
        this.onOutputTranscription = () => {};
        this.onOutputTranscriptionChunk = () => {}; // New callback for transcription chunks
        this.onOutputTranscriptionComplete = () => {}; // New callback for complete transcription
        this.onBlockedContent = () => {};
        
        this.setupWebSocket();
    }

    setupWebSocket() {
        this.ws.onopen = () => {
            console.log('WebSocket connection is opening...');
            this.onReady();
        };

        this.ws.onmessage = async (event) => {
            try {
                let response;
                if (event.data instanceof Blob) {
                    console.log('Received blob data, converting to text...');
                    const responseText = await event.data.text();
                    response = JSON.parse(responseText);
                } else {
                    response = JSON.parse(event.data);
                }
                
                console.log('WebSocket Response:', response);

                if (response.type === 'error') {
                    console.error('Server error:', response.data);
                    this.onError(response.data);
                    return;
                }

                if (response.ready) {
                    console.log('Received ready signal from server');
                    this.onReady();
                    return;
                }

                if (response.type === 'interrupted') {
                    console.log('Response interrupted:', response.data);
                    this.isSpeaking = false;
                    // Finalize any gathered text/transcription on interruption
                    if (this.isGatheringText) {
                        this.onTextComplete(this.currentTextChunks);
                        this.isGatheringText = false;
                        this.currentTextChunks = '';
                    }
                    if (this.isGatheringTranscription) {
                        this.onOutputTranscriptionComplete(this.currentTranscriptionChunks);
                        this.isGatheringTranscription = false;
                        this.currentTranscriptionChunks = '';
                    }
                    this.onInterrupted(response.data);
                } else if (response.type === 'audio') {
                    console.log('Received audio data');
                    this.onAudioData(response.data);
                } else if (response.type === 'text') {
                    console.log('Received text content:', response.data);
                    // Handle text chunks
                    if (!this.isGatheringText) {
                        this.isGatheringText = true;
                        this.currentTextChunks = '';
                    }
                    this.currentTextChunks += response.data;
                    // Call both old callback for backward compatibility and new chunk callback
                    this.onTextContent(response.data);
                    this.onTextChunk(response.data, this.currentTextChunks);
                } else if (response.type === 'turn_complete') {
                    console.log('Turn complete');
                    // Finalize text if we were gathering
                    if (this.isGatheringText) {
                        this.onTextComplete(this.currentTextChunks);
                        this.isGatheringText = false;
                        this.currentTextChunks = '';
                    }
                    // Finalize transcription if we were gathering
                    if (this.isGatheringTranscription) {
                        this.onOutputTranscriptionComplete(this.currentTranscriptionChunks);
                        this.isGatheringTranscription = false;
                        this.currentTranscriptionChunks = '';
                    }
                    this.onTurnComplete();
                } else if (response.type === 'function_call') {
                    console.log('Received function call:', response.data);
                    this.onFunctionCall(response.data);
                } else if (response.type === 'function_response') {
                    console.log('Received function response:', response.data);
                    this.onFunctionResponse(response.data);
                } else if (response.type === 'input_transcription') {
                    console.log('Received input transcription:', response.data);
                    this.onInputTranscription(response.data);
                } else if (response.type === 'output_transcription') {
                    console.log('Received output transcription:', response.data);
                    // Handle transcription chunks
                    if (!this.isGatheringTranscription) {
                        this.isGatheringTranscription = true;
                        this.currentTranscriptionChunks = '';
                    }
                    this.currentTranscriptionChunks += response.data;
                    // Call both old callback for backward compatibility and new chunk callback
                    this.onOutputTranscription(response.data);
                    this.onOutputTranscriptionChunk(response.data, this.currentTranscriptionChunks);
                } else if (response.type === 'blocked_content') {
                    console.log('Content blocked by safety filters:', response.data);
                    this.onBlockedContent(response.data);
                } else {
                    console.log('Received unknown message type:', response);
                }
            } catch (error) {
                console.error('Error parsing response:', error);
                console.error('Raw response data:', event.data);
                this.onError({
                    message: 'Error parsing response: ' + error.message,
                    error_type: 'client_error'
                });
            }
        };

        this.ws.onerror = (error) => {
            console.error('WebSocket Error:', error);
            this.onError({
                message: 'Connection error occurred',
                action: 'Please check your internet connection and try again',
                error_type: 'websocket_error'
            });
        };

        this.ws.onclose = (event) => {
            console.log('WebSocket connection closed:', {
                code: event.code,
                reason: event.reason,
                wasClean: event.wasClean
            });
            
            // Only show error if it wasn't a clean close
            if (!event.wasClean) {
                this.onError({
                    message: 'Connection was interrupted',
                    action: 'Please refresh the page to reconnect',
                    error_type: 'connection_closed'
                });
            }
        };
    }

    sendAudioChunk(base64Audio) {
        console.log('Sending audio chunk...');
        this.sendMessage({
            type: 'audio',
            data: base64Audio
        });
    }

    sendImage(base64Image) {
        console.log('Sending image data...');
        this.sendMessage({
            type: 'image',
            data: base64Image
        });
    }

    sendEndMessage() {
        console.log('Sending end message');
        this.sendMessage({
            type: 'end'
        });
    }

    sendTextMessage(text) {
        console.log('Sending text message');
        this.sendMessage({
            type: 'text',
            data: text
        });
    }

    sendMessage(message) {
        if (this.ws.readyState === WebSocket.OPEN) {
            console.log('Sending message:', {
                type: message.type,
                dataLength: message.data ? message.data.length : 0
            });
            this.ws.send(JSON.stringify(message));
        } else {
            const states = {
                0: 'CONNECTING',
                1: 'OPEN',
                2: 'CLOSING',
                3: 'CLOSED'
            };
            console.error('WebSocket is not open. Current state:', states[this.ws.readyState]);
            this.onError(`WebSocket is not ready (State: ${states[this.ws.readyState]}). Please try again.`);
        }
    }

    async ensureConnected() {
        console.log('Ensuring WebSocket connection...');
        if (this.ws.readyState === WebSocket.OPEN) {
            console.log('WebSocket already connected');
            return;
        }

        return new Promise((resolve, reject) => {
            const timeout = setTimeout(() => {
                console.error('Connection timeout after 5000ms');
                reject(new Error('Connection timeout'));
            }, 5000);

            const onOpen = () => {
                console.log('WebSocket connection established');
                clearTimeout(timeout);
                this.ws.removeEventListener('open', onOpen);
                this.ws.removeEventListener('error', onError);
                resolve();
            };

            const onError = (error) => {
                console.error('WebSocket connection failed:', error);
                clearTimeout(timeout);
                this.ws.removeEventListener('open', onOpen);
                this.ws.removeEventListener('error', onError);
                reject(error);
            };

            this.ws.addEventListener('open', onOpen);
            this.ws.addEventListener('error', onError);
        });
    }
}