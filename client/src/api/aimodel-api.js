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

export class AIModelAPI {
    constructor(endpoint = null) {
        this.endpoint = endpoint;
        this.ws = null;
        this.isProcessing = false;
        this.connect();
    }

    connect() {
        console.log('Initializing AIModelAPI with endpoint:', this.endpoint);
        this.ws = new WebSocket(this.endpoint);
        this.onReady = () => {};
        this.onAudioData = () => {};
        this.onAudioChunk = () => {};
        this.onAudioComplete = () => {};
        this.onTextContent = () => {};
        this.onTextChunk = () => {};
        this.onError = () => {};
        this.onTurnComplete = () => {};
        this.onInputTranscription = () => {}; 
        this.onBlockedContent = () => {};
        this.onConversationReset = () => {};
        this.onModelSwitched = () => {};
        this.onConfigReceived = () => {};
        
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

                if (response.ready) {
                    console.log('Received ready signal from server');
                    // Check if config is included in the ready message
                    if (response.config) {
                        console.log('Received server config:', response.config);
                        this.onConfigReceived(response.config);
                    }
                    this.onReady();
                    return;
                }

                switch (response.type) {
                    case 'error':
                        console.error('Server error:', response.data);
                        this.onError(response.data);
                        this.isProcessing = false;
                        break;
                    case 'audio':
                        console.log('Received audio data');
                        this.onAudioData(response.data);
                        break;
                    case 'audio_chunk':
                        console.log('Received streaming audio chunk');
                        this.onAudioChunk(response.data);
                        break;
                    case 'audio_complete':
                        console.log('Streaming audio complete');
                        this.onAudioComplete();
                        break;
                    case 'text_chunk':
                        console.log('Received text chunk:', response.data);
                        this.onTextChunk(response.data);
                        break;
                    case 'text':
                        console.log('Received text content:', response.data);
                        this.onTextContent(response.data);
                        break;
                    case 'turn_complete':
                        console.log('Turn complete');
                        this.isProcessing = false;
                        this.onTurnComplete();
                        break;
                    case 'input_transcription':
                        console.log('Received input transcription:', response.data);
                        this.onInputTranscription(response.data);
                        break;
                    case 'blocked_content':
                        console.log('Content blocked by safety filters:', response.data);
                        this.onBlockedContent(response.data);
                        break;
                    case 'conversation_reset':
                        console.log('Conversation reset confirmed');
                        this.onConversationReset();
                        break;
                    case 'model_switched':
                        console.log('Model switched:', response.data);
                        this.onModelSwitched(response.data);
                        break;
                    default:
                        console.log('Received unknown message type:', response);
                        break;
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

    sendAudioMessage(base64Audio, enableAudio = true, modelArmorEnabled = false, streamingEnabled = true) {
        console.log('Sending audio message...');
        this.isProcessing = true;
        this.sendMessage({
            type: 'audio',
            data: base64Audio,
            enable_audio: enableAudio,
            model_armor_enabled: modelArmorEnabled,
            streaming_enabled: streamingEnabled
        });
    }

    sendTextMessage(text, enableAudio = false, modelArmorEnabled = false, streamingEnabled = true) {
        console.log('Sending text message');
        this.isProcessing = true;
        this.sendMessage({
            type: 'text',
            data: text,
            enable_audio: enableAudio,
            model_armor_enabled: modelArmorEnabled,
            streaming_enabled: streamingEnabled
        });
    }

    resetConversation() {
        console.log('Resetting conversation');
        this.sendMessage({
            type: 'reset'
        });
    }

    switchModel(modelType) {
        console.log('Switching model to:', modelType);
        this.sendMessage({
            type: 'switch_model',
            model_type: modelType
        });
    }

    sendMessage(message) {
        if (this.ws.readyState === WebSocket.OPEN) {
            console.log('Sending message:', {
                type: message.type,
                dataLength: message.data ? message.data.length : 0,
                enableAudio: message.enable_audio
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