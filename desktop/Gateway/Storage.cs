using Microsoft.Data.Sqlite;
using System.Globalization;
using System.Text;

namespace Gateway;

public sealed class Storage
{
    readonly string connection;
    static Storage() => SQLitePCL.raw.SetProvider(new SQLitePCL.SQLite3Provider_winsqlite3());

    public Storage(string path)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!);
        connection = new SqliteConnectionStringBuilder { DataSource = path, DefaultTimeout = 3 }.ToString();
        using var db = Open();
        using var cmd = db.CreateCommand();
        cmd.CommandText = """
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS samples(
              session_id TEXT NOT NULL,seq INTEGER NOT NULL,received_at_utc TEXT NOT NULL,
              device_id INTEGER NOT NULL,temp_x10 INTEGER,rh_x10 INTEGER,status INTEGER NOT NULL,
              age_ms INTEGER,result TEXT NOT NULL,raw TEXT NOT NULL,
              PRIMARY KEY(session_id,seq));
            CREATE INDEX IF NOT EXISTS samples_utc ON samples(received_at_utc);
            CREATE INDEX IF NOT EXISTS samples_device ON samples(device_id,received_at_utc);
            """;
        cmd.ExecuteNonQuery();
    }

    SqliteConnection Open()
    {
        var db = new SqliteConnection(connection);
        db.Open();
        return db;
    }

    static string Stamp(DateTime time) => time.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture);

    public bool Insert(Sample s)
    {
        using var db = Open();
        using var cmd = db.CreateCommand();
        cmd.CommandText = """
            INSERT INTO samples(session_id,seq,received_at_utc,device_id,temp_x10,rh_x10,status,age_ms,result,raw)
            VALUES ($session,$seq,$utc,$id,$t,$h,$st,$age,$result,$raw)
            ON CONFLICT(session_id,seq) DO NOTHING;
            """;
        cmd.Parameters.AddWithValue("$session", s.Session);
        cmd.Parameters.AddWithValue("$seq", (long)s.Seq);
        cmd.Parameters.AddWithValue("$utc", Stamp(s.Utc));
        cmd.Parameters.AddWithValue("$id", s.Id);
        cmd.Parameters.AddWithValue("$t", (object?)s.Temp ?? DBNull.Value);
        cmd.Parameters.AddWithValue("$h", (object?)s.Rh ?? DBNull.Value);
        cmd.Parameters.AddWithValue("$st", s.State);
        cmd.Parameters.AddWithValue("$age", s.Age.HasValue ? (long)s.Age.Value : DBNull.Value);
        cmd.Parameters.AddWithValue("$result", s.Result);
        cmd.Parameters.AddWithValue("$raw", s.Raw);
        return cmd.ExecuteNonQuery() == 1;
    }

    public IEnumerable<Sample> Query(DateTime from, DateTime until, int id, int limit = -1)
    {
        if (from >= until) throw new ArgumentException("起始时间必须早于结束时间");
        using var db = Open();
        using var cmd = db.CreateCommand();
        cmd.CommandText = "SELECT session_id,seq,received_at_utc,device_id,temp_x10,rh_x10,status,age_ms,result,raw " +
            "FROM samples WHERE received_at_utc >= $from AND received_at_utc < $until " +
            (id == 0 ? "" : "AND device_id = $id ") + "ORDER BY received_at_utc DESC,rowid DESC LIMIT $limit";
        cmd.Parameters.AddWithValue("$from", Stamp(from));
        cmd.Parameters.AddWithValue("$until", Stamp(until));
        if (id != 0) cmd.Parameters.AddWithValue("$id", id);
        cmd.Parameters.AddWithValue("$limit", limit);
        using var r = cmd.ExecuteReader();
        while (r.Read())
            yield return new(r.GetString(0), (uint)r.GetInt64(1),
                DateTime.Parse(r.GetString(2), CultureInfo.InvariantCulture, DateTimeStyles.RoundtripKind),
                r.GetInt32(3), r.IsDBNull(4) ? null : r.GetInt32(4), r.IsDBNull(5) ? null : r.GetInt32(5),
                r.GetInt32(6), r.IsDBNull(7) ? null : (uint)r.GetInt64(7), r.GetString(8), r.GetString(9));
    }

    public int Export(string path, DateTime from, DateTime until, int id)
    {
        using var file = new StreamWriter(path, false, new UTF8Encoding(true));
        file.WriteLine("session_id,seq,received_at_utc,device_id,temp_x10,rh_x10,status,age_ms,result");
        int n = 0;
        foreach (var s in Query(from, until, id))
        {
            file.WriteLine(FormattableString.Invariant($"{s.Session},{s.Seq},{Stamp(s.Utc)},{s.Id},{s.Temp},{s.Rh},{s.State},{s.Age},{s.Result}"));
            ++n;
        }
        return n;
    }
}
