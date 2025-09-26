# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Model Armor integration for sanitizing user prompts and model responses
"""

import os
import logging
from typing import Optional, Dict, Any
from google.api_core.client_options import ClientOptions
from google.cloud import modelarmor_v1

logger = logging.getLogger(__name__)


class ModelArmorClient:
    """Client for Model Armor sanitization."""
    
    def __init__(self):
        self.project_id = os.getenv('PROJECT_ID')
        self.location_id = os.getenv('MODEL_ARMOR_LOCATION', 'us-central1')
        self.template_id = os.getenv('MODEL_ARMOR_TEMPLATE_ID')
        self.enabled = os.getenv('MODEL_ARMOR_ENABLED', 'false').lower() == 'true'
        
        self.client: Optional[modelarmor_v1.ModelArmorClient] = None
        
        if not self.enabled:
            logger.info("Model Armor is disabled")
            return
            
        if not all([self.project_id, self.template_id]):
            logger.warning("Model Armor configuration incomplete. Missing PROJECT_ID or MODEL_ARMOR_TEMPLATE_ID")
            self.enabled = False
            return
            
        try:
            # Create the Model Armor client
            self.client = modelarmor_v1.ModelArmorClient(
                transport="rest",
                client_options=ClientOptions(
                    api_endpoint=f"modelarmor.{self.location_id}.rep.googleapis.com"
                ),
            )
            logger.info(f"Model Armor client initialized for project {self.project_id}, location {self.location_id}, template {self.template_id}")
        except Exception as e:
            logger.error(f"Failed to initialize Model Armor client: {e}")
            self.enabled = False

    def _analyze_sanitization_result(self, sanitization_result: modelarmor_v1.SanitizationResult) -> Dict[str, Any]:
        """
        Analyze sanitization result and extract meaningful information.
        
        Args:
            sanitization_result: The SanitizationResult from Model Armor
            
        Returns:
            Dict with analysis results
        """
        blocked = False
        risk_level = 'low'
        triggered_filters = []
        filter_details = {}
        
        # Check overall filter match state
        if hasattr(sanitization_result, 'filter_match_state'):
            if sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
                blocked = True
                logger.warning("Content blocked by Model Armor - filter match found")
            elif sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.NO_MATCH_FOUND:
                logger.info("Content passed all Model Armor filters")
        
        # Analyze detailed filter results
        if hasattr(sanitization_result, 'filter_results') and sanitization_result.filter_results:
            for filter_name, filter_result in sanitization_result.filter_results.items():
                filter_details[filter_name] = {}
                
                # RAI Filter Analysis
                if hasattr(filter_result, 'rai_filter_result') and filter_result.rai_filter_result:
                    rai_result = filter_result.rai_filter_result
                    filter_details[filter_name]['type'] = 'rai'
                    filter_details[filter_name]['execution_state'] = rai_result.execution_state
                    filter_details[filter_name]['match_state'] = rai_result.match_state
                    
                    if rai_result.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
                        triggered_filters.append(filter_name)
                        risk_level = 'high'
                        
                        # Analyze individual RAI filter types
                        if hasattr(rai_result, 'rai_filter_type_results'):
                            rai_types = {}
                            for rai_type, rai_type_result in rai_result.rai_filter_type_results.items():
                                if rai_type_result.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
                                    rai_types[rai_type] = {
                                        'confidence_level': rai_type_result.confidence_level,
                                        'match_state': rai_type_result.match_state
                                    }
                            filter_details[filter_name]['rai_types'] = rai_types
                            logger.warning(f"RAI filter triggered for types: {list(rai_types.keys())}")
                
                # PI & Jailbreak Filter Analysis  
                elif hasattr(filter_result, 'pi_and_jailbreak_filter_result') and filter_result.pi_and_jailbreak_filter_result:
                    pi_result = filter_result.pi_and_jailbreak_filter_result
                    filter_details[filter_name]['type'] = 'pi_and_jailbreak'
                    filter_details[filter_name]['execution_state'] = pi_result.execution_state
                    filter_details[filter_name]['match_state'] = pi_result.match_state
                    
                    if pi_result.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
                        triggered_filters.append(filter_name)
                        risk_level = 'high'
                        if hasattr(pi_result, 'confidence_level'):
                            filter_details[filter_name]['confidence_level'] = pi_result.confidence_level
                        logger.warning(f"Prompt injection/jailbreak filter triggered")
                
                # Malicious URI Filter Analysis
                elif hasattr(filter_result, 'malicious_uri_filter_result') and filter_result.malicious_uri_filter_result:
                    uri_result = filter_result.malicious_uri_filter_result
                    filter_details[filter_name]['type'] = 'malicious_uris'
                    filter_details[filter_name]['execution_state'] = uri_result.execution_state
                    filter_details[filter_name]['match_state'] = uri_result.match_state
                    
                    if uri_result.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
                        triggered_filters.append(filter_name)
                        risk_level = 'high'
                        if hasattr(uri_result, 'malicious_uri_matched_items'):
                            uris = [item.uri for item in uri_result.malicious_uri_matched_items]
                            filter_details[filter_name]['malicious_uris'] = uris
                            logger.warning(f"Malicious URIs detected: {uris}")
                
                # SDP Filter Analysis
                elif hasattr(filter_result, 'sdp_filter_result') and filter_result.sdp_filter_result:
                    sdp_result = filter_result.sdp_filter_result
                    filter_details[filter_name]['type'] = 'sdp'
                    
                    if hasattr(sdp_result, 'inspect_result') and sdp_result.inspect_result:
                        inspect_result = sdp_result.inspect_result
                        filter_details[filter_name]['execution_state'] = inspect_result.execution_state
                        filter_details[filter_name]['match_state'] = inspect_result.match_state
                        
                        if inspect_result.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
                            triggered_filters.append(filter_name)
                            risk_level = 'medium'  # SDP is usually medium risk
                            if hasattr(inspect_result, 'findings'):
                                findings = [{'info_type': f.info_type, 'likelihood': f.likelihood} 
                                          for f in inspect_result.findings]
                                filter_details[filter_name]['findings'] = findings
                                logger.warning(f"SDP findings: {len(findings)} sensitive data items detected")
                
                # CSAM Filter Analysis
                elif hasattr(filter_result, 'csam_filter_filter_result') and filter_result.csam_filter_filter_result:
                    csam_result = filter_result.csam_filter_filter_result
                    filter_details[filter_name]['type'] = 'csam'
                    filter_details[filter_name]['execution_state'] = csam_result.execution_state
                    filter_details[filter_name]['match_state'] = csam_result.match_state
                    
                    if csam_result.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
                        triggered_filters.append(filter_name)
                        risk_level = 'high'
                        logger.warning(f"CSAM filter triggered")
        
        # Check invocation result
        invocation_success = True
        if hasattr(sanitization_result, 'invocation_result'):
            if sanitization_result.invocation_result == modelarmor_v1.InvocationResult.FAILURE:
                logger.error("All Model Armor filters failed to execute")
                invocation_success = False
            elif sanitization_result.invocation_result == modelarmor_v1.InvocationResult.PARTIAL:
                logger.warning("Some Model Armor filters failed to execute")
        
        # Check for custom error messages
        custom_error_code = None
        custom_error_message = None
        if hasattr(sanitization_result, 'sanitization_metadata') and sanitization_result.sanitization_metadata:
            metadata = sanitization_result.sanitization_metadata
            if hasattr(metadata, 'error_code') and metadata.error_code:
                custom_error_code = metadata.error_code
            if hasattr(metadata, 'error_message') and metadata.error_message:
                custom_error_message = metadata.error_message
                logger.info(f"Custom error message: {custom_error_message} (code: {custom_error_code})")
        
        return {
            'blocked': blocked,
            'risk_level': risk_level,
            'triggered_filters': triggered_filters,
            'filter_details': filter_details,
            'invocation_success': invocation_success,
            'custom_error_code': custom_error_code,
            'custom_error_message': custom_error_message,
            'filter_match_state': sanitization_result.filter_match_state if hasattr(sanitization_result, 'filter_match_state') else None,
            'invocation_result': sanitization_result.invocation_result if hasattr(sanitization_result, 'invocation_result') else None
        }
    
    async def _sanitize_content(self, text: str, content_type: str = "user_prompt") -> Dict[str, Any]:
        """
        Common sanitization method for both user prompts and model responses.
        
        Args:
            text: The text to sanitize
            content_type: Either "user_prompt" or "model_response"
            
        Returns:
            Dict containing sanitization results
        """
        if not self.enabled or not self.client:
            return {
                'sanitized': False,
                'text': text,
                'blocked': False,
                'risk_level': 'unknown',
                'error': None,
                'details': None
            }
        
        try:
            logger.info(f"Sanitizing {content_type} (length: {len(text)})")
            logger.debug(f"{content_type} content: {text[:100]}{'...' if len(text) > 100 else ''}")
            
            # Create data item
            data_item = modelarmor_v1.DataItem(text=text)
            
            # Prepare request based on content type
            if content_type == "user_prompt":
                request = modelarmor_v1.SanitizeUserPromptRequest(
                    name=f"projects/{self.project_id}/locations/{self.location_id}/templates/{self.template_id}",
                    user_prompt_data=data_item,
                )
                response = self.client.sanitize_user_prompt(request=request)
            else:  # model_response
                request = modelarmor_v1.SanitizeModelResponseRequest(
                    name=f"projects/{self.project_id}/locations/{self.location_id}/templates/{self.template_id}",
                    model_response_data=data_item,
                )
                response = self.client.sanitize_model_response(request=request)
            
            # Analyze the sanitization result
            sanitization_result = response.sanitization_result
            analysis = self._analyze_sanitization_result(sanitization_result)
            
            # Log results
            if analysis['blocked']:
                logger.warning(f"{content_type} blocked by Model Armor: {text[:50]}...")
                if analysis['triggered_filters']:
                    logger.warning(f"Triggered filters: {', '.join(analysis['triggered_filters'])}")
            else:
                logger.info(f"{content_type} passed all Model Armor filters")
            
            logger.info(f"{content_type} sanitization completed - blocked: {analysis['blocked']}, risk_level: {analysis['risk_level']}")
            
            return {
                'sanitized': True,
                'text': text,  # Model Armor doesn't modify content, just analyzes it
                'blocked': analysis['blocked'],
                'risk_level': analysis['risk_level'],
                'error': None,
                'details': {
                    'triggered_filters': analysis['triggered_filters'],
                    'filter_details': analysis['filter_details'],
                    'invocation_success': analysis['invocation_success'],
                    'custom_error_code': analysis['custom_error_code'],
                    'custom_error_message': analysis['custom_error_message'],
                    'filter_match_state': analysis['filter_match_state'],
                    'invocation_result': analysis['invocation_result']
                }
            }
            
        except Exception as e:
            logger.error(f"Error sanitizing {content_type}: {e}")
            return {
                'sanitized': False,
                'text': text,
                'blocked': False,
                'risk_level': 'unknown',
                'error': str(e),
                'details': None
            }
    
    async def sanitize_user_prompt(self, text: str) -> Dict[str, Any]:
        """
        Sanitize user prompt using Model Armor.
        
        Args:
            text: The user prompt to sanitize
            
        Returns:
            Dict containing sanitization results
        """
        return await self._sanitize_content(text, "user_prompt")
    
    async def sanitize_model_response(self, text: str) -> Dict[str, Any]:
        """
        Sanitize model response using Model Armor.
        
        Args:
            text: The model response to sanitize
            
        Returns:
            Dict containing sanitization results
        """
        return await self._sanitize_content(text, "model_response")

    def prepare_block_details(self, sanitization_result: Dict[str, Any], base_message: str, content_type: str, **additional_fields) -> Dict[str, Any]:
        """
        Prepare detailed blocking message from sanitization results.
        
        Args:
            sanitization_result: Result from Model Armor sanitization
            base_message: Base blocking message
            content_type: Type of content that was blocked
            **additional_fields: Additional fields to add to block details
            
        Returns:
            Dict containing detailed blocking information
        """
        block_details = {
            "message": base_message,
            "risk_level": sanitization_result['risk_level'],
            "content_type": content_type,
            **additional_fields
        }
        
        # Add specific details if available
        if sanitization_result.get('details'):
            details = sanitization_result['details']
            if details.get('triggered_filters'):
                block_details['triggered_filters'] = details['triggered_filters']
            if details.get('custom_error_message'):
                block_details['custom_message'] = details['custom_error_message']
            if details.get('custom_error_code'):
                block_details['custom_code'] = details['custom_error_code']
            
            # Add specific filter information
            filter_info = []
            for filter_name, filter_detail in details.get('filter_details', {}).items():
                if filter_name in details.get('triggered_filters', []):
                    info = {'filter': filter_name, 'type': filter_detail.get('type')}
                    if filter_detail.get('rai_types'):
                        info['rai_categories'] = list(filter_detail['rai_types'].keys())
                    elif filter_detail.get('malicious_uris'):
                        info['malicious_uris'] = filter_detail['malicious_uris']
                    filter_info.append(info)
            if filter_info:
                block_details['filter_details'] = filter_info
        
        return block_details


# Global instance
model_armor_client = ModelArmorClient()