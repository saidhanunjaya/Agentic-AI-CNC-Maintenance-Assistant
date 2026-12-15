package com.cnc.gateway;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

@RestController
@RequestMapping("/api")
@CrossOrigin(origins = "*")
public class CncGatewayController {

    private final RestClient restClient;

    public CncGatewayController(@Value("${python.api.base}") String pythonApiBase) {
        this.restClient = RestClient.builder()
                .baseUrl(pythonApiBase)
                .build();
    }

    @GetMapping("/status")
    public ResponseEntity<String> getStatus() {
        String body = restClient.get()
                .uri("/api/status")
                .retrieve()
                .body(String.class);
        return ResponseEntity.ok(body);
    }

    @GetMapping("/sensor")
    public ResponseEntity<String> getSensor(@RequestParam(required = false, defaultValue = "") String code) {
        String body = restClient.get()
                .uri(uriBuilder -> uriBuilder.path("/api/sensor").queryParam("code", code).build())
                .retrieve()
                .body(String.class);
        return ResponseEntity.ok(body);
    }

    @GetMapping("/analyze")
    public ResponseEntity<String> analyzeAlarm(@RequestParam String code) {
        String body = restClient.get()
                .uri(uriBuilder -> uriBuilder.path("/api/analyze").queryParam("code", code).build())
                .retrieve()
                .body(String.class);
        return ResponseEntity.ok(body);
    }
}

