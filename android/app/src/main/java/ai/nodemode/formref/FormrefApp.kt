package ai.nodemode.formref

import android.app.Application

class FormrefApp : Application() {
    val engine: Engine by lazy { Engine(this) }
}
