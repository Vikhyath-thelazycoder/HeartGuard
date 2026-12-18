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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import android.widget.Toast
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.lifecycleScope
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import dev.heartguard.app.data.AppPrefs
import dev.heartguard.app.data.BpStore
import dev.heartguard.app.data.DailySummaries
import dev.heartguard.app.data.ValidationLog
import dev.heartguard.app.data.DemoPlayer
import dev.heartguard.app.data.MonitorRepository
import dev.heartguard.app.engine.Emergency
import dev.heartguard.app.engine.EmergencyState
import dev.heartguard.app.online.AlertOutbox
import dev.heartguard.app.online.Online
import dev.heartguard.app.online.friendlyError
import dev.heartguard.app.service.MonitorService
import dev.heartguard.app.ui.screens.CaregiverScreen
import dev.heartguard.app.ui.screens.CaregiverStartScreen
import dev.heartguard.app.ui.screens.ContactsScreen
import dev.heartguard.app.ui.screens.EmergencyScreen
import dev.heartguard.app.ui.screens.LiveScreen
import dev.heartguard.app.ui.screens.OnboardingScreen
import dev.heartguard.app.ui.screens.PairScreen
import dev.heartguard.app.ui.screens.ProfileScreen
import dev.heartguard.app.ui.screens.RiskScreen
import dev.heartguard.app.ui.screens.RoleScreen
import dev.heartguard.app.ui.theme.HeartGuardTheme
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val prefs = AppPrefs(this)
        BpStore.load(this)
        val start = when {
            prefs.role == null -> "role"
            prefs.role == "caregiver" ->
                if (prefs.caregiverConsent && Online.session.value != null) "caregiver" else "caregiver_start"
            !prefs.consentGiven -> "onboarding"
            prefs.profile == null -> "profile"
            prefs.deviceAddress == null -> "pair"
            else -> "live"
        }
        if (start == "live") MonitorService.start(this)

        setContent {
            HeartGuardTheme {
                val emergency by Emergency.state.collectAsStateWithLifecycle()
                val outbox by AlertOutbox.items.collectAsStateWithLifecycle()
                val alarming = emergency != EmergencyState.Monitoring
                LaunchedEffect(alarming) {
                    // Show over the lock screen and wake it only while an alarm is up.
                    if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O_MR1) {
                        setShowWhenLocked(alarming)
                        setTurnScreenOn(alarming)
                    }
                }
                val nav = rememberNavController()
                fun go(route: String) = nav.navigate(route) { popUpTo(0) }
                Scaffold { pad ->
                    Box(Modifier.fillMaxSize().padding(pad), contentAlignment = Alignment.TopCenter) {
                        NavHost(nav, startDestination = start) {
                            composable("role") {
                                RoleScreen(
                                    onPatient = { prefs.role = "patient"; go("onboarding") },
                                    onCaregiver = { prefs.role = "caregiver"; go("caregiver_start") },
                                )
                            }
                            composable("caregiver_start") {
                                CaregiverStartScreen(
                                    onSignedIn = { prefs.caregiverConsent = true; go("caregiver") },
                                    onBack = { prefs.role = "patient"; go("onboarding") },
                                )
                            }
                            composable("caregiver") {
                                CaregiverScreen(onSignedOut = { go("caregiver_start") })
                            }
                            composable("contacts") {
                                ContactsScreen(onBack = { go("live") })
                            }
                            composable("ecg") { dev.heartguard.app.ui.screens.EcgScreen { nav.popBackStack() } }
                            composable("risk") {
                                RiskScreen(prefs.profile, onBack = { go("live") })
                            }
                            composable("onboarding") {
                                OnboardingScreen { prefs.consentGiven = true; go("profile") }
                            }
                            composable("profile") {
                                ProfileScreen(prefs.profile) { prefs.profile = it; go("pair") }
                            }
                            composable("pair") {
                                PairScreen(onDemo = { nav.navigate("ecg") }) { kit ->
                                    prefs.deviceAddress = kit.address
                                    MonitorService.start(this@MainActivity)
                                    go("live")
                                }
                            }
                            composable("live") {
                                LiveScreen(
                                    onContacts = { nav.navigate("contacts") },
                                    onEcg = { nav.navigate("ecg") },
                                    onRisk = { nav.navigate("risk") },
                                    onRetry = { MonitorService.retry(this@MainActivity) },
                                    onStop = { MonitorService.stop(this@MainActivity) },
                                    onDeleteData = {
                                        lifecycleScope.launch {
                                            // Online first: once the local keys are gone the account cannot be reached.
                                            try {
                                                Online.deleteMyData()
                                            } catch (e: Exception) {
                                                Toast.makeText(this@MainActivity, "Online data not deleted: ${friendlyError(e)}", Toast.LENGTH_LONG).show()
                                                return@launch
                                            }
                                            MonitorService.stop(this@MainActivity)
                                            prefs.clearAll()
                                            Online.clearLocal()
                                            AlertOutbox.clear()
                                            DemoPlayer.stop()
                                            MonitorRepository.clear()
                                            BpStore.clear()
                                            DailySummaries.clear()
                                            ValidationLog.clear()
                                            Emergency.reset()
                                            go("role")
                                        }
                                    },
                                )
                            }
                        }
                        if (alarming) {
                            val sent = emergency as? EmergencyState.AlertSent
                            EmergencyScreen(
                                emergency,
                                alert = sent?.let { s -> outbox.firstOrNull { it.atMs == s.atMs } },
                                onImOk = { Emergency.imOk(System.currentTimeMillis()) },
                                onResolved = {
                                    AlertOutbox.resolveLatest()
                                    Emergency.resolve(System.currentTimeMillis())
                                },
                            )
                        }
                    }
                }
            }
        }
    }
}
