package dev.heartguard.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Scaffold
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import dev.heartguard.app.data.AppPrefs
import dev.heartguard.app.data.MonitorRepository
import dev.heartguard.app.service.MonitorService
import dev.heartguard.app.ui.screens.LiveScreen
import dev.heartguard.app.ui.screens.OnboardingScreen
import dev.heartguard.app.ui.screens.PairScreen
import dev.heartguard.app.ui.screens.ProfileScreen
import dev.heartguard.app.ui.theme.HeartGuardTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val prefs = AppPrefs(this)
        val start = when {
            !prefs.consentGiven -> "onboarding"
            prefs.profile == null -> "profile"
            prefs.deviceAddress == null -> "pair"
            else -> "live"
        }
        if (start == "live") MonitorService.start(this)

        setContent {
            HeartGuardTheme {
                val nav = rememberNavController()
                fun go(route: String) = nav.navigate(route) { popUpTo(0) }
                Scaffold { pad ->
                    Box(Modifier.fillMaxSize().padding(pad), contentAlignment = Alignment.TopCenter) {
                        NavHost(nav, startDestination = start) {
                            composable("onboarding") {
                                OnboardingScreen { prefs.consentGiven = true; go("profile") }
                            }
                            composable("profile") {
                                ProfileScreen(prefs.profile) { prefs.profile = it; go("pair") }
                            }
                            composable("pair") {
                                PairScreen { kit ->
                                    prefs.deviceAddress = kit.address
                                    MonitorService.start(this@MainActivity)
                                    go("live")
                                }
                            }
                            composable("live") {
                                LiveScreen(
                                    onStop = { MonitorService.stop(this@MainActivity) },
                                    onDeleteData = {
                                        MonitorService.stop(this@MainActivity)
                                        prefs.clearAll()
                                        MonitorRepository.clear()
                                        go("onboarding")
                                    },
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
