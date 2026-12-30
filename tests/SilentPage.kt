package com.music.bitchord.founder

import android.content.Context
import com.music.bitchord.data.LocalMediaRepository
import com.music.bitchord.data.model.Song

/** Adapter used by the disposable, offline .benchmark app only. */
internal object SilentPage {
    lateinit var context: Context
    data class Page(val songs:List<Song>,val continuation:String?=null)
    suspend fun browseSongs(key:String):Result<Page> = runCatching {
        check(key=="VLPLU0I09Udd19A")
        val byTitle=LocalMediaRepository.getLocalMusic(context).associateBy { it.title }
        Page(listOf("End of Beginning","Happy new year","Last Christmas","Snowman","Extra fixture").mapNotNull { byTitle[it] })
    }
}
