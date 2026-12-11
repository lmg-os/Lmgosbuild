plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    lint {
        abortOnError = false
        checkReleaseBuilds = false
    }
    namespace = "com.mineswordteam.lmgconnector"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.mineswordteam.lmgconnector"
        minSdk = 24            // Android 7.0
        targetSdk = 35         // Android 15
        versionCode = 4
        versionName = "1.3"
    }

    signingConfigs {
        // one fixed key, so every new build can be installed over the previous one (a key per build would force an uninstall)
        create("lmg") {
            storeFile = file("lmg-connector.keystore")
            storePassword = "lmgconnector"
            keyAlias = "lmgconnector"
            keyPassword = "lmgconnector"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("lmg")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
}
